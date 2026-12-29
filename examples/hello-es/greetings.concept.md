# Módulo: Saludos

El saludo a quien escribe su nombre.

# Actor: Visitante

Cualquiera que abra el programa.

# Acción: Saludar

Quién: un Visitante.

Requiere:
- un Nombre (texto de como máximo 50 caracteres), de lo contrario "Escribe tu nombre, como máximo 50 caracteres."

Devuelve: el texto "¡Hola, {Nombre}!".

## Ejemplos

### Saludo
Cuando: un Visitante ejecuta Saludar con Nombre "Anna".
Entonces: devuelve "¡Hola, Anna!".

### Nombre vacío o solo con espacios
Cuando: un Visitante ejecuta Saludar con Nombre <Nombre>.

| Nombre | Entonces |
|---|---|
| "" | rechazada con "Escribe tu nombre, como máximo 50 caracteres." |
| "   " | rechazada con "Escribe tu nombre, como máximo 50 caracteres." |

### Espacios alrededor del nombre
Cuando: un Visitante ejecuta Saludar con Nombre "  Anna ".
Entonces: devuelve "¡Hola, Anna!".
