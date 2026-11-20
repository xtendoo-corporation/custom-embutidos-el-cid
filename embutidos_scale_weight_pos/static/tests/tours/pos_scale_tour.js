import * as ProductScreen from "@point_of_sale/../tests/pos/tours/utils/product_screen_util";
import * as Dialog from "@point_of_sale/../tests/generic_helpers/dialog_util";
import * as Chrome from "@point_of_sale/../tests/pos/tours/utils/chrome_util";
import * as Numpad from "@point_of_sale/../tests/generic_helpers/numpad_util";
import { registry } from "@web/core/registry";

// fetch simulado del puente: /peso devuelve window.__reading
const realFetch = window.fetch;
let installed = false;
function setReading(peso, estable = true, confirmada = estable) {
    window.__reading = { peso, estable, confirmada, estado: estable ? "A" : "!" };
}
function installMock() {
    if (installed) {
        return;
    }
    installed = true;
    setReading(0);
    window.fetch = async (url, options) => {
        if (String(url).endsWith("/peso")) {
            return new Response(JSON.stringify(window.__reading), {
                status: 200,
                headers: { "Content-Type": "application/json" },
            });
        }
        return realFetch(url, options);
    };
}
const reading = (name, ...args) => ({
    trigger: "body",
    run() {
        installMock();
        setReading(...args);
    },
});
// Espera para comprobar que algo NO cambia
const wait = (ms) => ({
    trigger: "body",
    run: async () => new Promise((resolve) => setTimeout(resolve, ms)),
});

registry.category("web_tour.tours").add("embutidos_scale_weight_pos_tour", {
    steps: () =>
        [
            Chrome.startPoS(),
            Dialog.confirm("Open Register"),
            // Peso estable en la báscula, pero la línea seleccionada no es de pesar: no se toca
            reading("x", 2.5),
            ProductScreen.clickDisplayedProduct("Articulo Normal", true, "1.0", "3.0"),
            wait(1500),
            ProductScreen.selectedOrderlineHasDirect("Articulo Normal", "1.00", "3.00"),
            // Se selecciona un producto a pesar con el peso ya estable: 2.5 - tara 0.5 = 2.0 kg
            ProductScreen.clickDisplayedProduct("Queso Pesado", true),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "2.00", "20.00"),
            // Peso inestable: no se aplica
            reading("x", 4.5, false),
            wait(1500),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "2.00", "20.00"),
            // Peso estable nuevo: 3.5 - 0.5 = 3.0
            reading("x", 3.5, true),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "3.00", "30.00"),
            // Cantidad tecleada a mano: no se pisa mientras el peso sea el mismo
            Numpad.click("5"),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "5.00", "50.00"),
            wait(1500),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "5.00", "50.00"),
            // Báscula vacía y peso nuevo: 1.7 - 0.5 = 1.2
            reading("x", 0, true),
            wait(1200),
            reading("x", 1.7, true),
            ProductScreen.selectedOrderlineHasDirect("Queso Pesado", "1.20", "12.00"),
        ].flat(),
});
