## [17.0.1.10.2] - 2026-12-16

### Fixed

- Corrige la ampliación automática de una reserva al validar una recepción encadenada. `stock.move._action_assign` usa el control de disponibilidad de Odoo y mantiene el bloqueo de cantidades forzadas manualmente. [TKT 7959](https://www.aitic.com.ar/odoo/helpdesk.ticket/8461)
