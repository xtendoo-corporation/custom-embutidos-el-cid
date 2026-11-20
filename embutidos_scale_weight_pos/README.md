# embutidos_scale_weight_pos

Punto de venta: cuando la báscula da un peso **estable**, lo escribe como **cantidad de la línea seleccionada**.
Depende de `point_of_sale` y de `embutidos_scale_weight` (usa su puente local, su tara y su registro).

## Activación

Ajustes → Punto de venta → (elegir el TPV) → *Connected Devices* → **Scale Auto-weight**.
Es un ajuste **por TPV** (`pos.config.scale_auto_weight`). Mantén desactivada la *Electronic Scale* estándar de Odoo
(la de IoT Box): abre su propia pantalla de báscula y chocaría con esta.

## Reglas

| Situación | Qué hace |
|---|---|
| Línea seleccionada de un producto **«To Weigh With Scale»** y peso estable | Escribe `peso − tara` convertido a la unidad del producto. |
| Línea seleccionada de un producto normal | No toca nada. |
| Peso inestable | Espera. No escribe. |
| Peso ya aplicado y la báscula sigue igual | **No lo reescribe** (tampoco pisa una cantidad tecleada a mano). |
| Peso distinto estable, o la báscula se vació y vuelve a haber peso | Lo aplica a la línea seleccionada. |
| Peso estable y no hay producto a pesar seleccionado | Queda pendiente: se aplica al seleccionar uno (con el peso aún sobre la báscula). |
| Neto ≤ 0 tras la tara, o unidad que no es de peso | Avisa una vez y no escribe. |
| Puente caído / báscula sin datos | Avisa una vez ("Scale not reachable") y avisa al recuperarse. |
| Pantalla de pago/recibo u orden cerrada | No escribe. |

- Cada peso aplicado se guarda en el **registro de pesadas** de `embutidos_scale_weight` (Inventario → Informes → Scale Weighings).
- Tara y URL del puente: las mismas que en inventario (ficha del producto / Preferencias del usuario / Ajustes).
- Un peso se aplica **una sola vez**: si lo borras o lo cambias a mano y quieres volver a pesar, levanta el producto
  de la báscula (queda vacía) y vuelve a ponerlo, o cambia el peso.

## Cómo se usa en caja

1. Pon el producto en la báscula.
2. Pulsa el producto en el TPV: la línea se crea y la cantidad pasa al peso estable (menos la tara).
3. Retira el producto; al vaciarse la báscula queda lista para el siguiente.

## Pruebas

```bash
odoo -d <bd_de_pruebas> -i embutidos_scale_weight_pos --test-tags /embutidos_scale_weight_pos --stop-after-init --screencasts=
```

Un tour del TPV con el puente simulado: producto normal no se toca; peso con tara se aplica; peso inestable se ignora;
cantidad tecleada a mano no se pisa; báscula vacía + peso nuevo se aplica; registro de pesadas.

## Limitaciones

- El peso se aplica solo en la **pantalla de venta** y a la **línea seleccionada**.
- Solo productos con «To Weigh With Scale» (`to_weight`). No usa el campo `is_weighed` de `embutidos_product`.
- No probado con la báscula real en el TPV ni en móvil/tablet; sí con el puente simulado en Chromium headless.
- Sondea al puente cada 500 ms mientras el TPV está abierto y visible (a `127.0.0.1`: el puente debe estar en el mismo equipo que el navegador).
- Si el TPV se usa offline, no obtiene la URL del puente hasta que haya conexión con Odoo.
