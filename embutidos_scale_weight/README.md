# embutidos_scale_weight

Widget `scale_weight` para campos `Float` con botón **Pesar**. Llama al puente local
(`scale_bridge/`) y escribe el peso estable en el campo. PDF completo en `doc/documentacion_bascula.pdf`.

## Funciones

| Función | Detalle |
|---|---|
| Botón **Pesar** + atajo **Alt+B** | Lee `GET {puente}/peso/estable`. Solo aparece si el campo es editable. |
| Estados y avisos | Azul listo · girando leyendo · amarillo error/timeout/lectura inválida · rojo sin conexión. Cualquier fallo avisa y **no toca el campo**. |
| **Unidad de medida** | Convierte kg a la unidad de la línea (kg, g, lb…). Si la unidad no es de peso (unidades, docenas…) **rechaza** pesar con un aviso. |
| **Tara por producto** | Campo *Scale Tare (kg)* en la ficha del producto. Se resta del peso leído. Si el neto es ≤ 0 se avisa y no se escribe. |
| **Registro de pesadas** | Inventario → Informes → *Scale Weighings* (solo responsables de inventario): usuario, fecha, producto, lectura, tara, neto, valor escrito, código de estado. |
| **Marca "pesado con báscula"** | Campo `scale_weighed` en movimientos y líneas de operación (columna opcional). Se pierde si luego se cambia la cantidad a mano. |
| **URL por usuario** | Preferencias del usuario → *Scale Bridge URL*. Si se rellena, sustituye a la global (otro PC/puerto/báscula). |
| **Probar conexión** | Ajustes → Inventario → *Scale Bridge* → botón *Test connection* (consulta `/salud` desde el navegador). |

Integraciones incluidas: cantidad de las líneas del albarán y cantidad por línea del diálogo *Detalles*
(operaciones con lote).

## Uso en otros campos

```xml
<field name="mi_campo" widget="scale_weight"
       options="{'timeout': 8, 'product_field': 'product_id', 'uom_field': 'product_uom_id'}"/>
```

- `product_field`: campo con el producto (para la tara). Por defecto `product_id`.
- `uom_field`: campo con la unidad. Por defecto `product_uom_id` o `product_uom`; si no están en la vista se usa la unidad del producto; sin producto se asume kg.
- Para la marca de pesada, añade `<field name="scale_weighed" invisible="1"/>` si el modelo la tiene.
- Para otros modelos (TPV, fabricación, conteos de inventario) basta con aplicar el widget al campo Float
  correspondiente; **no hay integración hecha** en esos flujos.

## Configuración

- URL global: Ajustes → Inventario → *Scale Bridge* (`embutidos_scale_weight.bridge_url`, por defecto `http://127.0.0.1:8765`).
- URL por usuario: Preferencias → *Scale Bridge URL* (prioridad sobre la global).
- Tara: ficha del producto → *Scale Tare (kg)*.
- Permisos: el registro de pesadas solo lo lee `stock.group_stock_manager`; lo crean todos los usuarios a través de la ruta del módulo.

## Odoo por HTTPS + puente por HTTP

La página (https://odoo...) hace `fetch` a `http://127.0.0.1:PUERTO` («contenido mixto»). Chrome/Edge/Firefox
lo permiten para `127.0.0.1`/`localhost`. Chrome/Edge recientes pueden pedir permiso de «acceso a la red local»
la primera vez. Safari lo bloquea. **No verificado con HTTPS real**: pruébalo en tu entorno.
El puente debe tener en `SCALE_ALLOWED_ORIGINS` el origen exacto de Odoo.

## Pruebas

```bash
odoo -d <bd_de_pruebas> -i embutidos_scale_weight --test-tags /embutidos_scale_weight --stop-after-init
# si el contenedor tiene screencasts activado, añade:  --screencasts=
```

12 tests: lógica de servidor (conversión de unidades, tara, unidad incompatible, URL por usuario, marca de pesada,
rutas y registro) y 3 tours con `fetch` simulado (sin conexión, 408, lectura inestable, neto ≤ 0, tara, Alt+B,
diálogo Detalles con lote, guardado, botón *Test connection*).

Pruebas manuales con báscula simulada: ver `scale_bridge/README.md`.
