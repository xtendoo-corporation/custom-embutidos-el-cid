import * as ProductScreen from "@point_of_sale/../tests/pos/tours/utils/product_screen_util";
import * as PaymentScreen from "@point_of_sale/../tests/pos/tours/utils/payment_screen_util";
import * as ReceiptScreen from "@point_of_sale/../tests/pos/tours/utils/receipt_screen_util";
import * as Dialog from "@point_of_sale/../tests/generic_helpers/dialog_util";
import * as Chrome from "@point_of_sale/../tests/pos/tours/utils/chrome_util";
import { registry } from "@web/core/registry";

// QZ Tray simulado: registra lo que se enviaría a la impresora.
function installQzMock() {
    window.__qzPrints = [];
    let active = false;
    window.qz = {
        security: {
            setCertificatePromise() {},
            setSignatureAlgorithm() {},
            setSignaturePromise() {},
        },
        websocket: {
            isActive: () => active,
            connect: async () => {
                active = true;
            },
            disconnect: async () => {
                active = false;
            },
        },
        printers: { find: async (name) => name },
        configs: { create: (printer) => ({ printer }) },
        print: async (config, data) => {
            window.__qzPrints.push({
                printer: config.printer,
                format: data[0].format,
                type: data[0].type,
                data: data[0].data,
            });
        },
    };
}

registry.category("web_tour.tours").add("embutidos_pos_ticket_report_tour", {
    steps: () =>
        [
            Chrome.startPoS(),
            Dialog.confirm("Open Register"),
            { trigger: "body", run: installQzMock },
            ProductScreen.addOrderline("Desk Pad", "1", "2"),
            ProductScreen.clickPayButton(),
            PaymentScreen.clickPaymentMethod("Cash"),
            PaymentScreen.clickValidate(),
            ReceiptScreen.isShown(),
            {
                content: "El ticket se ha enviado a la impresora POS-80-TEST por QZ Tray",
                trigger: "body",
                timeout: 15000,
                run() {
                    const prints = window.__qzPrints || [];
                    const ok =
                        prints.length === 2 &&
                        prints.every((p) => p.printer === "POS-80-TEST") &&
                        prints[0].type === "pixel" &&
                        prints[1].type === "raw" &&
                        prints[1].data === "1D564200";
                    if (!ok) {
                        throw new Error(`Impresiones QZ inesperadas: ${JSON.stringify(prints)}`);
                    }
                },
            },
        ].flat(),
});
