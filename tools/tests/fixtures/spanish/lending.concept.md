# Módulo: Préstamos

# Concepto: Vecino

Tiene:
- un Nombre (texto)
- un Correo electrónico (dirección de correo), único, de lo contrario "Este correo ya está en uso."

Identificado por: Nombre.

# Concepto: Categoría

Tiene:
- un Título (texto), único

# Concepto: Herramienta

Tiene:
- un Título (texto)
- una o más Categorías
- un Estado (uno de: disponible, en préstamo)
- una Nota (texto largo), opcional

Estados: disponible, en préstamo.
Estado inicial: disponible.

# Concepto: Préstamo

Tiene:
- un Vecino
- una Herramienta
- una Fecha de inicio (fecha), asignada por el sistema
- una Fecha de devolución (fecha), opcional
- de 0 a 3 Avisos (número entero)

Reglas:
- un Préstamo está activo cuando la Fecha de devolución falta
- un Préstamo está vencido cuando el Préstamo está activo y la Fecha límite ha pasado
- la Fecha límite de un Préstamo es la Fecha de inicio más 14 días
- un Vecino no puede tener más de 3 Préstamos activos, de lo contrario "El vecino tiene demasiados préstamos."
- la Fecha de inicio no puede cambiar después de la creación, de lo contrario "La fecha de inicio es fija."

# Actor: Socio

Es: un Vecino.

# Acción: Inscribirse

Quién: cualquiera.

Requiere:
- los datos de un Vecino

Efecto:
- se crea un Vecino con los datos indicados

## Ejemplos

### Vecino nuevo
Cuando: un Socio ejecuta Inscribirse con Nombre "Ann" y Correo electrónico "ann@example.org".
Entonces:
- existe un Vecino "Ann"

# Acción: Añadir herramienta

Quién: un Socio.

Requiere:
- los datos de una Herramienta

Efecto:
- se crea una Categoría con Título "Nueva", si falta
- se crea una Herramienta con los datos indicados

## Ejemplos

### Herramienta nueva
Cuando: un Socio ejecuta Añadir herramienta con Título "Taladro".
Entonces:
- existe una Herramienta "Taladro"

# Acción: Tomar prestado

Quién: un Socio.

Requiere:
- una Herramienta

Cuando:
- la Herramienta está disponible, de lo contrario "La herramienta no está disponible."

Efecto:
- se crea un Préstamo con Vecino el Socio que ejecuta, Herramienta la Herramienta, Fecha de inicio hoy
- el Estado de la Herramienta pasa a ser en préstamo
- se pide al Cartero la operación Enviar mensaje con el Correo electrónico del Vecino

## Ejemplos

### Herramienta disponible
Dado:
- una Herramienta "Taladro" que está disponible
Cuando: un Socio ejecuta Tomar prestado con Herramienta "Taladro".
Entonces:
- el Estado de la Herramienta es en préstamo

### Herramienta en préstamo
Dado: como en "Herramienta disponible", y además:
- el Estado de la Herramienta "Taladro" es en préstamo
Cuando: un Socio ejecuta Tomar prestado con Herramienta "Taladro".
Entonces: rechazada con "La herramienta no está disponible."

### Demasiados préstamos
Dado:
- un Vecino "Ann" con 3 Préstamos activos
Cuando: un Socio ejecuta Tomar prestado con Herramienta "Taladro".
Entonces: rechazada con "El vecino tiene demasiados préstamos."

# Acción: Devolver

Quién: un Socio.

Requiere:
- un Préstamo

Efecto:
- la Fecha de devolución del Préstamo pasa a ser hoy
- el Estado de la Herramienta pasa a ser disponible

## Ejemplos

### Devolución
Cuando: un Socio ejecuta Devolver con Préstamo "Taladro".
Entonces:
- el Estado de la Herramienta es disponible

# Reacción: Noticia de préstamo

Cuando: se crea un Préstamo.

Efecto:
- se envía al Vecino, mediante Cartero, el mensaje Recibo
- los Avisos del Préstamo aumentan en 1

# Reacción: Recordatorio diario

Cada día a las 08:00.

Para cada Préstamo vencido:
- se envía al Vecino, mediante Cartero, el mensaje Recibo

# Consulta: Mis préstamos

Quién: un Socio.
Lista: los Préstamos del Vecino.
Ordenado por: Fecha de inicio, primero la más reciente.

# Consulta: Estantería

Quién: un Socio.
Lista: las Herramientas, sin orden garantizado.

# Mensaje: Recibo

Asunto: Tu préstamo
Texto: Tomaste prestado {Título de la Herramienta} el {Fecha de inicio}.

# Sistema externo: Cartero

Sabe hacer:
- Enviar mensaje con una dirección. Resultados: enviado, rechazado.

Si rechazado: el Préstamo no cambia.
Si no responde: el Préstamo no cambia.

# Pantalla: Inicio

Para: un Socio.
Inicial: sí.

Muestra:
- el resultado de Mis préstamos
- el resultado de Estantería

Permite:
- Tomar prestado, con confirmación "¿Tomar prestado {Título}?", si la Herramienta tiene una Nota
- Inscribirse
- Añadir herramienta
- ir a la Pantalla Mostrador de devoluciones

# Pantalla: Mostrador de devoluciones

Para: un Socio.
Sobre: un Préstamo.

Muestra:
- la Fecha límite del Préstamo

Permite:
- Devolver
- volver a Inicio
