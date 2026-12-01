/* global qz */
import { patch } from "@web/core/utils/patch";
import { rpc } from "@web/core/network/rpc";
import { user } from "@web/core/user";
import OrderPaymentValidation from "@point_of_sale/app/utils/order_payment_validation";

let qzLoaded = null;
function loadQz() {
    if (window.qz) {
        return Promise.resolve();
    }
    if (!qzLoaded) {
        qzLoaded = new Promise((resolve, reject) => {
            const script = document.createElement("script");
            script.src = "/base_report_to_printer_qztray/static/src/lib/qz-tray.js";
            script.onload = resolve;
            script.onerror = () => reject(new Error("No se pudo cargar qz-tray.js"));
            document.head.appendChild(script);
        });
    }
    return qzLoaded;
}

function setupQzSecurity() {
    const fetchText = (url) =>
        fetch(url, { cache: "no-store", headers: { "Content-Type": "text/plain" } }).then(
            (r) => r.text().then((t) => (r.ok ? t : Promise.reject(t)))
        );
    qz.security.setCertificatePromise((resolve, reject) =>
        fetchText("/qz-certificate").then(resolve, reject)
    );
    qz.security.setSignatureAlgorithm("SHA512");
    qz.security.setSignaturePromise((toSign) => (resolve, reject) =>
        fetchText(`/qz-sign-message?request=${toSign}`).then(resolve, reject)
    );
}

async function printViaQz(info, orderId) {
    await loadQz();
    setupQzSecurity();
    const data = await rpc("/web/dataset/call_kw", {
        model: "ir.actions.report",
        method: "get_qz_tray_data",
        args: [info.report_id, [orderId], "pdf", info.report_name],
        kwargs: { data: {}, context: user.context },
    });
    let printerName = info.printer_name;
    const connectOpts = {};
    if (printerName.includes("\\")) {
        [connectOpts.host, printerName] = printerName.split("\\");
    }
    if (!qz.websocket.isActive()) {
        await qz.websocket.connect(connectOpts);
    }
    try {
        const printer = await qz.printers.find(printerName);
        // Blanco y negro puro y más resolución: evita los huecos/grises
        // claros que una térmica no llega a pintar.
        const config = qz.configs.create(printer, {
            colorType: "blackwhite",
            density: 300,
            rasterize: true,
        });
        await qz.print(config, data);
        if (info.auto_cut) {
            // ESC/POS: GS V 66 0 = avanza hasta la posición de corte y corta.
            const rawConfig = qz.configs.create(printer);
            await qz.print(rawConfig, [
                { type: "raw", format: "command", flavor: "hex", data: "1D564200" },
            ]);
        }
    } finally {
        await qz.websocket.disconnect();
    }
}

patch(OrderPaymentValidation.prototype, {
    async afterOrderValidation() {
        const res = await super.afterOrderValidation(...arguments);
        await this.printTicketReport();
        return res;
    },

    /**
     * Cada vez que se paga un pedido, intenta imprimir el informe "Ticket TPV"
     * en la impresora configurada en Impresoras > Informes. Nunca bloquea el
     * flujo del TPV: los errores solo se notifican.
     */
    async printTicketReport() {
        const order = this.order;
        // Solo si el pedido ya está en servidor (id numérico).
        if (!order || typeof order.id !== "number") {
            return;
        }
        try {
            const info = await rpc("/web/dataset/call_kw", {
                model: "pos.order",
                method: "get_ticket_print_info",
                args: [order.id],
                kwargs: { context: user.context },
            });
            if (!info || info.action !== "server" || !info.printer_id) {
                return;
            }
            if (info.backend === "qztray") {
                await printViaQz(info, order.id);
            } else {
                await rpc("/web/dataset/call_kw", {
                    model: "ir.actions.report",
                    method: "print_document",
                    args: [[info.report_id], [order.id]],
                    kwargs: { context: user.context },
                });
            }
        } catch (error) {
            console.error("[embutidos_pos_ticket_report] Error al imprimir el ticket", error);
            this.pos.notification.add("No se pudo imprimir el ticket: " + (error?.message || error), {
                type: "danger",
            });
        }
    },
});
