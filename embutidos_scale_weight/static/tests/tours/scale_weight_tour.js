import { registry } from "@web/core/registry";

// fetch simulado: /peso/estable consume la cola de respuestas.
const queue = [];
const realFetch = window.fetch;
let installed = false;
// Solo se activa dentro de estos tours (el bundle de tests lo cargan los tours de todos los módulos).
function installMock() {
    if (!installed) {
        installed = true;
        window.fetch = mockedFetch;
    }
}
const mockedFetch = async (url, options) => {
    const u = String(url);
    const json = (status, body) =>
        new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
    if (u.includes("/peso/estable")) {
        const item = queue.shift();
        if (item === "network_error") {
            throw new TypeError("Failed to fetch");
        }
        return json(item.status, item.body);
    }
    return realFetch(url, options);
};
const weigh = (next, expectedBtnClass, root = "") => [
    {
        trigger: `${root} .o_scale_weight_btn`.trim(),
        run() {
            queue.push(next);
            document.querySelector(`${root} .o_scale_weight_btn`.trim()).click();
        },
    },
    { trigger: `${root} .o_scale_weight_btn.${expectedBtnClass}`.trim() },
];
const stable = (peso) => ({ status: 200, body: { peso, estado: "A", estable: true } });

registry.category("web_tour.tours").add("embutidos_scale_weight_tour", {
    steps: () => [
        { trigger: ".o_data_row [name=quantity]", run() { installMock(); document.querySelector(".o_data_row [name=quantity]").click(); } },
        // Sin conexión: el campo no cambia, botón en rojo
        ...weigh("network_error", "btn-danger"),
        // Timeout del puente (408)
        ...weigh({ status: 408, body: { error: "timeout" } }, "btn-warning"),
        // Lectura inestable aunque la respuesta sea 200: se rechaza
        ...weigh({ status: 200, body: { peso: 9.9, estado: "!", estable: false } }, "btn-warning"),
        // Peso neto <= 0 tras restar la tara del producto (0.2 kg): se rechaza
        ...weigh(stable(0.15), "btn-warning"),
        // Hasta aquí el campo NO debe haberse tocado
        { trigger: ".o_data_row [name=quantity] input:value(0)" },
        // Lectura estable correcta: 2.7 - tara 0.2 = 2.5
        ...weigh(stable(2.7), "btn-primary"),
        { trigger: ".o_data_row [name=quantity] input:value(2.50)" },
        // Atajo de teclado Alt+B: 4.2 - 0.2 = 4.0
        {
            trigger: ".o_data_row [name=quantity] input",
            run() {
                queue.push(stable(4.2));
                document.querySelector(".o_data_row [name=quantity] input").dispatchEvent(
                    new KeyboardEvent("keydown", { key: "b", altKey: true, bubbles: true })
                );
            },
        },
        { trigger: ".o_data_row [name=quantity] input:value(4.00)" },
        { trigger: ".o_form_button_save", run: "click" },
        { trigger: "body:not(:has(.o_form_button_save:visible))" },
    ],
});

// Diálogo "Detalles": cantidad de una línea de operación con lote.
registry.category("web_tour.tours").add("embutidos_scale_weight_details_tour", {
    steps: () => [
        { trigger: ".o_data_row button[name=action_show_details]", run() { installMock(); document.querySelector(".o_data_row button[name=action_show_details]").click(); } },
        { trigger: ".modal .o_data_row [name=quantity]", run: "click" },
        ...weigh(stable(3.45), "btn-primary", ".modal"), // 3.45 - tara 0.2 = 3.25
        { trigger: ".modal .o_data_row [name=quantity] input:value(3.25)" },
        { trigger: ".modal .modal-footer .btn-primary", run: "click" },
        { trigger: "body:not(:has(.modal))" },
    ],
});

// Ajustes: botón "Probar conexión"
registry.category("web_tour.tours").add("embutidos_scale_weight_settings_tour", {
    steps: () => [
        { trigger: ".o_scale_bridge_test button", run: "click" },
        { trigger: ".o_scale_bridge_test .text-danger" }, // sin puente en el test: aviso de error
    ],
});
