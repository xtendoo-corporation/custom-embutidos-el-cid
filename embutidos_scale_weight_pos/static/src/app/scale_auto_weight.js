import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { patch } from "@web/core/utils/patch";
import { PosStore } from "@point_of_sale/app/services/pos_store";

const POLL_INTERVAL = 500; // ms entre lecturas del puente
const EMPTY_THRESHOLD = 0.0005; // kg: por debajo se considera la báscula vacía
const PREPARE_TTL = 60 * 1000; // ms que se reutiliza la tara/factor de un producto

/**
 * Decide cuándo hay un peso "nuevo" que aplicar. Un peso estable y confirmado empieza un
 * *episodio*; el episodio solo cambia si el peso cambia o si la báscula se vacía. Así un
 * peso ya aplicado no se reescribe (ni pisa una cantidad tecleada a mano) por una pequeña
 * oscilación de la báscula.
 */
export class ScaleEpisodeTracker {
    constructor(tolerance = EMPTY_THRESHOLD) {
        this.tolerance = tolerance;
        this.episode = 0;
        this.lastWeight = null;
    }

    /** @returns {{settled: boolean, weight: number, episode: number}} */
    update(reading) {
        const weight = reading && Number.isFinite(reading.peso) ? reading.peso : 0;
        if (weight <= EMPTY_THRESHOLD) {
            this.lastWeight = null;
            return { settled: false, weight, episode: this.episode };
        }
        const settled = !!(reading.confirmada ?? reading.estable) && reading.estable !== false;
        if (settled && (this.lastWeight === null || Math.abs(weight - this.lastWeight) > this.tolerance)) {
            this.episode += 1;
            this.lastWeight = weight;
        }
        return { settled, weight, episode: this.episode };
    }
}

patch(PosStore.prototype, {
    async setup() {
        await super.setup(...arguments);
        if (this.config.scale_auto_weight) {
            this._scaleStart();
        }
    },

    _scaleStart() {
        this._scale = {
            tracker: new ScaleEpisodeTracker(),
            appliedEpisode: null,
            url: null,
            busy: false,
            connected: null, // null = desconocido, true/false
            prepared: new Map(), // product_id -> { at, data }
        };
        this._scaleTimer = setInterval(() => this._scaleTick(), POLL_INTERVAL);
    },

    async _scaleTick() {
        const sc = this._scale;
        if (sc.busy || document.hidden) {
            return;
        }
        sc.busy = true;
        try {
            const reading = await this._scaleRead();
            if (reading) {
                await this._scaleHandle(reading);
            }
        } catch (error) {
            console.warn("Scale auto-weight:", error);
        } finally {
            sc.busy = false;
        }
    },

    async _scaleRead() {
        const sc = this._scale;
        try {
            if (!sc.url) {
                sc.url = (await rpc("/embutidos_scale_weight/config")).bridge_url;
            }
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), POLL_INTERVAL * 0.9);
            let response;
            try {
                response = await fetch(`${sc.url}/peso`, { signal: controller.signal, cache: "no-store" });
            } finally {
                clearTimeout(timer);
            }
            if (!response.ok) {
                // 503: puerto cerrado o sin datos; el puente responde, pero no hay báscula.
                this._scaleSetConnected(false);
                return null;
            }
            const data = await response.json();
            this._scaleSetConnected(true);
            return data;
        } catch {
            this._scaleSetConnected(false);
            return null;
        }
    },

    _scaleSetConnected(connected) {
        const sc = this._scale;
        if (sc.connected === connected) {
            return;
        }
        const previous = sc.connected;
        sc.connected = connected;
        if (connected === false) {
            this.notification.add(_t("Scale not reachable: weight will not be filled in automatically."), {
                type: "warning",
                title: _t("Scale"),
            });
        } else if (previous === false) {
            this.notification.add(_t("Scale connected."), { type: "success", title: _t("Scale") });
        }
    },

    /** Línea candidata: seleccionada, de un producto "pesar con báscula" y en la pantalla de venta. */
    _scaleTargetLine() {
        if (this.router.state.current !== "ProductScreen") {
            return null;
        }
        const order = this.getOrder();
        if (!order || order.finalized) {
            return null;
        }
        const line = order.getSelectedOrderline();
        return line && line.product_id?.to_weight ? line : null;
    },

    async _scalePrepare(productId) {
        const cache = this._scale.prepared.get(productId);
        if (cache && Date.now() - cache.at < PREPARE_TTL) {
            return cache.data;
        }
        const data = await rpc("/embutidos_scale_weight/prepare", {
            product_id: productId,
            uom_id: false,
        });
        this._scale.prepared.set(productId, { at: Date.now(), data });
        return data;
    },

    async _scaleHandle(reading) {
        const sc = this._scale;
        const state = sc.tracker.update(reading);
        if (!state.settled || state.episode === sc.appliedEpisode) {
            return;
        }
        const line = this._scaleTargetLine();
        if (!line) {
            return; // el peso queda pendiente hasta que se seleccione un producto a pesar
        }
        const prep = await this._scalePrepare(line.product_id.id);
        // Un peso se aplica una sola vez, también si se rechaza (evita avisos repetidos).
        sc.appliedEpisode = state.episode;
        if (!prep.compatible) {
            this.notification.add(prep.message, { type: "warning", title: _t("Scale") });
            return;
        }
        const net = state.weight - prep.tare_kg;
        if (net <= 0) {
            this.notification.add(
                _t("Net weight is %s kg after subtracting the tare (%s kg).", net.toFixed(3), prep.tare_kg),
                { type: "warning", title: _t("Scale") }
            );
            return;
        }
        const quantity = Math.round(net * prep.factor * 1000) / 1000;
        // La línea pudo cambiar mientras se pedía la tara.
        if (this._scaleTargetLine() !== line) {
            sc.appliedEpisode = null;
            return;
        }
        line.setQuantity(quantity);
        this.numberBuffer.reset();
        rpc("/embutidos_scale_weight/log", {
            res_model: "pos.order.line",
            res_id: 0,
            field_name: "qty",
            product_id: line.product_id.id,
            uom_id: prep.uom_id,
            raw_weight: state.weight,
            tare: prep.tare_kg,
            net_weight: net,
            value: quantity,
            estado: reading.estado,
        }).catch(() => {});
    },
});
