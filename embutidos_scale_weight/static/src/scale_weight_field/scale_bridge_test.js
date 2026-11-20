import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { standardWidgetProps } from "@web/views/widgets/standard_widget_props";

import { Component, useState } from "@odoo/owl";

/**
 * Botón "Probar conexión" de Ajustes: consulta /salud del puente desde el navegador
 * (el servidor no puede hacerlo: 127.0.0.1 es el PC del usuario).
 */
export class ScaleBridgeTest extends Component {
    static template = "embutidos_scale_weight.ScaleBridgeTest";
    static props = { ...standardWidgetProps };

    setup() {
        this.state = useState({ busy: false, ok: null, message: "" });
    }

    get urlFromForm() {
        return (this.props.record.data.scale_weight_bridge_url || "").trim().replace(/\/+$/, "");
    }

    async onTest() {
        this.state.busy = true;
        this.state.ok = null;
        // Usa la URL escrita en el formulario (aunque no esté guardada) y, si está vacía, la efectiva.
        let url = this.urlFromForm;
        try {
            if (!url) {
                url = (await rpc("/embutidos_scale_weight/config")).bridge_url;
            }
            const controller = new AbortController();
            const timer = setTimeout(() => controller.abort(), 4000);
            const response = await fetch(`${url}/salud`, { signal: controller.signal, cache: "no-store" });
            clearTimeout(timer);
            const data = await response.json();
            if (!data.puerto_abierto) {
                this.state.ok = false;
                this.state.message = _t("Bridge reachable, but the serial port is closed (%s).", data.error || data.puerto);
            } else if (!data.recibiendo_datos) {
                this.state.ok = false;
                this.state.message = _t("Bridge and port OK, but no data from the scale.");
            } else {
                this.state.ok = true;
                this.state.message = _t("Connection OK: the scale is sending data.");
            }
        } catch {
            this.state.ok = false;
            this.state.message = _t("Cannot connect to %s (bridge stopped, CORS or browser block).", url);
        } finally {
            this.state.busy = false;
        }
    }
}

registry.category("view_widgets").add("scale_bridge_test", { component: ScaleBridgeTest });
