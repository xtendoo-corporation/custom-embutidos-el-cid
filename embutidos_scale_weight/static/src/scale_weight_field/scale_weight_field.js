import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";
import { useHotkey } from "@web/core/hotkeys/hotkey_hook";
import { FloatField, floatField } from "@web/views/fields/float/float_field";

import { Component, useState } from "@odoo/owl";

const DEFAULT_TIMEOUT = 5; // segundos esperando peso estable
const UOM_FIELDS = ["product_uom_id", "product_uom"];

const idOf = (value) => (value ? (Array.isArray(value) ? value[0] : value.id) : false);

/**
 * Campo Float con botón "Pesar": consulta GET /peso/estable del puente local y
 * escribe el peso en el campo. Nunca modifica el campo si no hay lectura válida.
 *
 * - Convierte kg a la unidad de la línea y rechaza unidades que no son de peso.
 * - Resta la tara del producto (campo "Scale Tare" del producto).
 * - Atajo Alt+B.
 */
export class ScaleWeightField extends Component {
    static template = "embutidos_scale_weight.ScaleWeightField";
    static components = { FloatField };
    static props = {
        ...FloatField.props,
        timeout: { type: Number, optional: true },
        productField: { type: String, optional: true },
        uomField: { type: String, optional: true },
    };

    setup() {
        this.notification = useService("notification");
        // status: idle | reading | error | offline
        this.state = useState({ status: "idle", message: "" });
        useHotkey("alt+b", () => this.onWeigh(), {
            bypassEditableProtection: true,
            isAvailable: () => !this.props.readonly,
        });
    }

    get floatProps() {
        const { timeout, productField, uomField, ...props } = this.props;
        return props;
    }

    get timeout() {
        return this.props.timeout > 0 ? this.props.timeout : DEFAULT_TIMEOUT;
    }

    get buttonTitle() {
        return this.state.message || _t("Read weight from scale (Alt+B)");
    }

    get data() {
        return this.props.record.data;
    }

    get productId() {
        return idOf(this.data[this.props.productField || "product_id"]);
    }

    get uomId() {
        const names = this.props.uomField ? [this.props.uomField] : UOM_FIELDS;
        for (const name of names) {
            if (name in this.data) {
                return idOf(this.data[name]);
            }
        }
        return false;
    }

    _fail(status, message) {
        this.state.status = status;
        this.state.message = message;
        this.notification.add(message, { type: "warning", title: _t("Scale") });
    }

    async onWeigh() {
        if (this.state.status === "reading" || this.props.readonly) {
            return;
        }
        this.state.status = "reading";
        this.state.message = "";
        let prep;
        try {
            prep = await rpc("/embutidos_scale_weight/prepare", {
                product_id: this.productId,
                uom_id: this.uomId,
            });
        } catch {
            return this._fail("error", _t("Could not get the scale configuration from Odoo."));
        }
        if (!prep.compatible) {
            return this._fail("error", prep.message);
        }
        const controller = new AbortController();
        // Margen sobre el timeout del puente para que responda él primero (408).
        const timer = setTimeout(() => controller.abort(), (this.timeout + 3) * 1000);
        let response;
        try {
            response = await fetch(`${prep.bridge_url}/peso/estable?timeout=${this.timeout}`, {
                signal: controller.signal,
                cache: "no-store",
            });
        } catch {
            return this._fail(
                "offline",
                _t("Cannot connect to the scale bridge at %s. Is it running?", prep.bridge_url)
            );
        } finally {
            clearTimeout(timer);
        }
        let data = null;
        try {
            data = await response.json();
        } catch {
            // cuerpo no JSON: se trata como error abajo
        }
        if (response.status === 408) {
            return this._fail("error", _t("No stable weight received. Wait for the scale to settle."));
        }
        if (!response.ok) {
            return this._fail("error", _t("Scale error: %s", (data && data.error) || response.status));
        }
        if (!data || typeof data.peso !== "number" || !Number.isFinite(data.peso) || !data.estable) {
            return this._fail("error", _t("Invalid reading received from the scale."));
        }
        const net = data.peso - prep.tare_kg;
        if (net <= 0) {
            return this._fail(
                "error",
                prep.tare_kg
                    ? _t("Net weight is %s kg after subtracting the tare (%s kg).", net.toFixed(3), prep.tare_kg)
                    : _t("The scale reads %s kg: nothing to weigh.", data.peso.toFixed(3))
            );
        }
        const value = Math.round(net * prep.factor * 1e6) / 1e6;
        const changes = { [this.props.name]: value };
        if ("scale_weighed" in this.props.record.fields) {
            changes.scale_weighed = true;
        }
        try {
            await this.props.record.update(changes);
        } catch (error) {
            this.state.status = "idle";
            throw error;
        }
        this.state.status = "idle";
        this.state.message = "";
        // Trazabilidad: si falla el registro no se molesta al usuario.
        rpc("/embutidos_scale_weight/log", {
            res_model: this.props.record.resModel,
            res_id: this.props.record.resId || 0,
            field_name: this.props.name,
            product_id: this.productId,
            uom_id: prep.uom_id || this.uomId,
            raw_weight: data.peso,
            tare: prep.tare_kg,
            net_weight: net,
            value,
            estado: data.estado,
        }).catch(() => {});
    }
}

export const scaleWeightField = {
    ...floatField,
    component: ScaleWeightField,
    displayName: _t("Scale weight"),
    supportedOptions: [
        ...floatField.supportedOptions,
        {
            label: _t("Timeout (s)"),
            name: "timeout",
            type: "number",
            default: DEFAULT_TIMEOUT,
            help: _t("Seconds to wait for a stable weight."),
        },
        {
            label: _t("Product field"),
            name: "product_field",
            type: "string",
            help: _t("Field with the product (tare lookup). Default: product_id."),
        },
        {
            label: _t("Unit field"),
            name: "uom_field",
            type: "string",
            help: _t("Field with the unit of measure. Default: product_uom_id or product_uom."),
        },
    ],
    supportedTypes: ["float"],
    extractProps: (params) => ({
        ...floatField.extractProps(params),
        timeout: params.options.timeout,
        productField: params.options.product_field,
        uomField: params.options.uom_field,
    }),
};

registry.category("fields").add("scale_weight", scaleWeightField);
