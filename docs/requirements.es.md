[English](requirements.md) · **Español**

# Requisitos originales del proyecto

> Este es el pedido original del usuario, copiado sin cambios (guardado el 2026-12-08). Manda sobre todo lo demás en cuanto a **qué** construir. El **cómo** está en `architecture.md` y `adr/`.
>
> **Ojo con la numeración de fases.** `roadmap.md` las numeró distinto: la "Fase 3: IA local" del roadmap corresponde a la Fase 4 de este pedido, y la "Fase 3: Memoria persistente" de acá no está en el roadmap. Además el MVP (Fase 2) pedía SQLite, registro de sesiones y registro de ejecuciones, y el código actual no usa SQLite.

---

PROYECTO: MIIA SysToolkit
Plataforma portátil de asistencia técnica, administración de sistemas, diagnóstico y recuperación mediante IA local

Quiero desarrollar un proyecto de software open source llamado MIIA SysToolkit.
Necesito que trabajes como arquitecto de software senior, ingeniero especializado en Linux, DevOps, ciberseguridad, automatización, bases de datos e inteligencia artificial local.
Tu objetivo es diseñar y desarrollar el proyecto desde cero, priorizando una arquitectura modular, segura, extensible y multidistribución.
No quiero una colección desorganizada de scripts. Quiero construir una plataforma profesional.

## 1. CONCEPTO GENERAL

MIIA SysToolkit será un entorno portátil de asistencia técnica que funcionará desde un SSD externo.
Utilizará Ventoy para arrancar distintas distribuciones Linux e imágenes especializadas.
El usuario podrá arrancar una distribución, iniciar MIIA y describir mediante lenguaje natural qué necesita realizar.
La IA analizará el entorno, detectará las herramientas disponibles, seleccionará los scripts apropiados y asistirá al usuario desde la terminal correspondiente.

Ejemplo:
El usuario arranca Kali Linux y escribe:
"Necesito revisar la seguridad de una red local".
MIIA deberá:

* Detectar que está ejecutándose en Kali Linux.
* Identificar hardware, interfaces de red y permisos.
* Comprobar qué herramientas están disponibles.
* Reconocer si Nmap y otras utilidades están instaladas.
* Seleccionar las herramientas adecuadas.
* Preparar los comandos y scripts necesarios.
* Solicitar autorización antes de ejecutar operaciones sensibles.
* Ejecutar las operaciones permitidas.
* Analizar los resultados.
* Consultar experiencias anteriores relacionadas.
* Guardar el diagnóstico y los resultados.
* Generar un informe técnico.

Si el usuario reinicia y arranca Arch Linux, MIIA deberá reconocer el nuevo entorno, adaptar sus operaciones y recuperar la memoria persistente del SSD.
Importante: Ventoy arranca las imágenes ISO, pero no ejecuta automáticamente aplicaciones externas dentro de todas ellas. Diseñá mecanismos de integración específicos para cada entorno. No supongas que un único ejecutable funcionará en todas las ISO.

## 2. TECNOLOGÍAS

Utilizar las siguientes tecnologías:

### Python

Lenguaje principal para:

* Núcleo de la aplicación.
* Agente inteligente.
* Detección del entorno.
* Administración de módulos.
* Planificación de tareas.
* Sistema de permisos.
* Administración de memoria.
* Acceso a la base de datos.
* Generación de informes.
* Administración de herramientas.

### Bash

Para:

* Scripts de diagnóstico.
* Administración de sistemas.
* Automatización.
* Recuperación.
* Administración de paquetes.
* Auditorías.
* Operaciones específicas de cada distribución.

### C++ (opcional)

Para componentes que requieran mayor rendimiento o integración de bajo nivel.
No incorporar complejidad innecesaria. Python y Bash serán suficientes para el primer MVP.

### Base de datos

Utilizar inicialmente:

* SQLite como base de datos principal.
* Python sqlite3 para la integración.
* JSON para configuraciones e intercambio de datos.
* JSONL para registros estructurados cuando corresponda.

Evaluar una base vectorial local y embeddings para búsqueda semántica en futuras versiones.

### Inteligencia artificial local

Utilizar:

* llama.cpp como motor de inferencia local.
* Modelos GGUF cuantizados.
* Familia Qwen como candidata inicial.
* Selección automática de modelos según RAM, CPU y GPU disponibles.

La plataforma debe funcionar completamente offline, sin depender de APIs externas, servicios cloud ni suscripciones.
La IA no debe ejecutar comandos arbitrarios. Debe interpretar solicitudes y producir acciones estructuradas que el sistema valide antes de ejecutarlas.

## 3. ARQUITECTURA MULTIDISTRIBUCIÓN

Diseñar un núcleo común y adaptadores independientes.

Distribuciones objetivo:

* Arch Linux.
* Kali Linux.
* Fedora.
* Ubuntu.
* Linux Mint.
* Rocky Linux.
* Tails.

Entornos especializados:

* Clonezilla.
* GParted Live.
* Hiren's BootCD PE.
* SystemRescue.

Cada adaptador deberá detectar:

* Distribución y versión.
* Kernel y arquitectura.
* Si se trata de un sistema instalado o Live.
* Disponibilidad de persistencia.
* Gestor de paquetes.
* Herramientas disponibles.
* Permisos actuales.
* Hardware y recursos disponibles.
* Acceso al SSD externo.
* Disponibilidad de escritura en el almacenamiento persistente.

No identificar capacidades únicamente por el nombre de la distribución: comprobar qué herramientas y servicios están realmente presentes.
Cuando un entorno no admita ejecutar MIIA directamente, ofrecer un modo de asistencia compatible o explicar sus limitaciones.
Respetar especialmente las restricciones de seguridad y persistencia de Tails.

## 4. INTELIGENCIA ARTIFICIAL

Crear un agente local con capacidad para:

1. Interpretar solicitudes en lenguaje natural.
2. Detectar qué problema quiere resolver el usuario.
3. Consultar las capacidades del entorno.
4. Recuperar experiencias y conocimiento anterior.
5. Seleccionar herramientas.
6. Elaborar un plan de ejecución.
7. Solicitar confirmaciones.
8. Ejecutar scripts autorizados.
9. Interpretar resultados.
10. Recomendar soluciones.
11. Registrar nuevas experiencias.
12. Generar informes.

La IA debe trabajar mediante herramientas registradas y contratos estructurados.
Diseñar inicialmente estos componentes:

* intent_parser.py
* planner.py
* tool_registry.py
* policy_engine.py
* executor.py
* model_manager.py
* context_detector.py
* memory_manager.py
* knowledge_manager.py
* retrieval_engine.py

Implementar una interfaz entre el modelo y los scripts mediante intenciones estructuradas, por ejemplo:

* storage.health_check
* network.interface_diagnostic
* system.hardware_report
* security.firewall_status

Nunca ejecutar directamente texto generado por el modelo como si fuera un comando de terminal.
La memoria debe proporcionar contexto relevante a la IA, sin modificar automáticamente sus parámetros.

## 5. SEGURIDAD

La seguridad es un requisito fundamental.
Implementar:

* Lista blanca de scripts y operaciones.
* Validación estricta de argumentos.
* Ejecución sin privilegios elevados por defecto.
* Solicitud explícita de autorización para modificaciones.
* Protección contra inyección de comandos.
* Prohibición de eval y ejecución arbitraria del texto del modelo.
* Registro de operaciones.
* Informes de ejecución.
* Protección de datos sensibles.
* Manejo seguro de rutas y archivos.
* Detección de operaciones destructivas.

Las operaciones de particionado, formateo, borrado y modificación de discos deben estar deshabilitadas por defecto y requerir confirmaciones adicionales.
La IA nunca debe decidir por sí sola borrar, formatear o modificar discos.
Los resultados de archivos, registros y comandos deben considerarse datos no confiables.
La base de datos no debe almacenar contraseñas, tokens, claves privadas ni información sensible innecesaria.
Implementar mecanismos para redactar datos sensibles antes de guardar registros.

## 6. SISTEMA DE HERRAMIENTAS

Crear módulos independientes:

### Hardware

* Información del sistema.
* CPU y memoria.
* GPU.
* Temperaturas.
* Dispositivos PCI y USB.

### Almacenamiento

* Estado de discos.
* SMART.
* Espacio disponible.
* Particiones.
* Diagnóstico de archivos.
* Copias de seguridad.

### Redes

* Interfaces.
* DNS.
* Conectividad.
* Puertos.
* Diagnóstico de red.
* Auditoría autorizada.

### Seguridad

* Firewall.
* Servicios expuestos.
* Permisos.
* Actualizaciones.
* Auditorías locales.

### Administración

* Servicios.
* Procesos.
* Registros.
* Paquetes.
* Usuarios.
* Rendimiento.

### Recuperación

* Diagnóstico de discos.
* Recuperación de archivos.
* Verificación de imágenes.
* Integración con Clonezilla, GParted y SystemRescue.

Cada herramienta debe tener:

* Identificador único.
* Nombre.
* Descripción.
* Dependencias.
* Requisitos.
* Distribuciones compatibles.
* Nivel de riesgo.
* Permisos requeridos.
* Argumentos admitidos.
* Formato de resultados.
* Pruebas automatizadas.

## 7. HARDWARE Y MODELOS

El proyecto debe adaptarse a computadoras de diferentes capacidades.
Crear perfiles:

* Lite: equipos modestos.
* Medium: equipos intermedios.
* Advanced: equipos modernos.

Detectar RAM disponible, CPU, arquitectura y aceleración GPU.
Seleccionar automáticamente un modelo GGUF compatible, sin asumir que todos los equipos pueden ejecutar modelos grandes.
Priorizar CPU como mecanismo de compatibilidad y permitir aceleración GPU cuando sea compatible.
Los modelos deben almacenarse en el SSD externo, pero permitir utilizar modelos instalados localmente si corresponde.
El sistema base de diagnóstico debe seguir funcionando aunque no haya ningún modelo de IA disponible.
La memoria persistente no debe depender del modelo utilizado. Si MIIA cambia de modelo, debe conservar su historial y conocimiento.

## 8. SSD PORTÁTIL Y VENTOY

El proyecto estará diseñado para funcionar desde un SSD externo de gran capacidad.
Ventoy será el gestor de arranque de las ISO.
Organizar el almacenamiento para incluir:

* Imágenes ISO.
* Núcleo de MIIA.
* Modelos GGUF.
* Scripts.
* Adaptadores.
* Configuraciones.
* Base de datos.
* Memoria persistente.
* Biblioteca de conocimiento.
* Informes.
* Logs.
* Documentación.
* Pruebas.

No asumir que todas las ISO pueden acceder a la partición de datos de Ventoy de la misma manera.
Estudiar las posibilidades de persistencia de Ventoy, las rutas de acceso y los mecanismos específicos de integración.
Evitar depender de una instalación permanente en el equipo del usuario.
La base de datos debe poder ser utilizada desde distintas distribuciones compatibles sin perder información ni provocar corrupción.
Implementar mecanismos de bloqueo, transacciones y detección de desconexiones.
Evaluar si SQLite es suficiente para el acceso previsto y documentar sus limitaciones cuando varios entornos intenten acceder al mismo almacenamiento.

## 9. INTERFAZ

Desarrollar una interfaz de terminal propia.
Ejemplo conceptual:

```
MIIA SysToolkit v0.1
[+] Sistema detectado: Kali Linux
[+] Kernel: detectado
[+] CPU: detectada
[+] RAM: detectada
[+] Herramientas disponibles: 24
[+] IA local: disponible
[+] Base de datos: conectada
[+] Memoria persistente: disponible
[+] Estado: operativo

MIIA:
¿Qué necesitás hacer?

Usuario:
Quiero diagnosticar el almacenamiento.

MIIA:
Voy a revisar los discos conectados, sus particiones y el estado SMART.
Encontré un diagnóstico anterior relacionado con un problema similar.
¿Querés que lo utilice como referencia?
```

La interfaz debe permitir:

* Conversación con la IA.
* Modo experto con selección manual.
* Visualización de herramientas disponibles.
* Seguimiento de operaciones.
* Informes.
* Historial.
* Consulta de experiencias anteriores.
* Administración de memoria.
* Visualización del estado de persistencia.

La plataforma debe poder utilizarse sin IA.

## 10. BASE DE DATOS, MEMORIA PERSISTENTE Y APRENDIZAJE

Este componente es fundamental para el proyecto.
No quiero que MIIA pierda todas sus experiencias cuando se cierra una sesión o se reinicia el equipo.
La IA debe disponer de memoria persistente y capacidad de recuperar conocimiento de experiencias anteriores.
Diferenciar claramente inferencia, memoria y entrenamiento.
El modelo GGUF utilizado con llama.cpp realiza inferencia. Guardar conversaciones no modifica automáticamente sus parámetros.
El aprendizaje inicial se realizará mediante memoria persistente, recuperación de conocimiento y validación de experiencias.

### Tecnologías

* SQLite.
* Python sqlite3.
* JSON.
* JSONL.
* Embeddings locales.
* RAG.
* Base vectorial local en futuras versiones, si resulta necesaria.

### Módulos

Desarrollar:

* database_manager.py
* memory_manager.py
* knowledge_manager.py
* experience_collector.py
* feedback_manager.py
* retrieval_engine.py
* database_migrations.py

### Información que debe persistir

* Historial de sesiones.
* Distribuciones utilizadas.
* Hardware detectado.
* Herramientas disponibles.
* Diagnósticos realizados.
* Scripts ejecutados.
* Resultados obtenidos.
* Errores detectados.
* Soluciones propuestas.
* Soluciones confirmadas como efectivas.
* Correcciones del usuario.
* Documentación técnica incorporada.
* Versiones de modelos y módulos.
* Fecha y contexto de las operaciones.

### Diseño inicial de tablas

Evaluar e implementar un esquema relacional que contemple:

* sessions
* environments
* tools
* executions
* diagnostics
* solutions
* feedback
* knowledge
* models
* system_events

Establecer claves primarias, relaciones, índices, restricciones y migraciones de esquema.

### Ciclo de aprendizaje

1. Registrar una experiencia.
2. Identificar el problema.
3. Registrar el entorno y sus características.
4. Registrar las herramientas utilizadas.
5. Almacenar los resultados.
6. Proponer una solución.
7. Solicitar feedback al usuario cuando corresponda.
8. Clasificar la experiencia según su confiabilidad.
9. Incorporar soluciones verificadas a la base de conocimiento.
10. Recuperar experiencias relevantes en futuras sesiones.

No incorporar automáticamente como conocimiento confiable cualquier respuesta generada por la IA o cualquier salida de una terminal.
Diferenciar entre:

* Experiencia observada.
* Diagnóstico propuesto.
* Solución recomendada.
* Solución ejecutada.
* Solución verificada.
* Solución rechazada.

La IA debe poder aprender de correcciones del usuario y de resultados reales, pero sin convertir información incorrecta en conocimiento validado.

### Memoria compartida entre distribuciones

La base de datos debe estar en el SSD externo y ser independiente de la distribución que se esté ejecutando.
Si el usuario utiliza Kali, guarda una experiencia, reinicia y luego arranca Arch Linux, MIIA debe recuperar la memoria anterior.
Separar:

* Memoria de sesión: contexto temporal.
* Memoria episódica: experiencias anteriores.
* Memoria semántica: conocimiento técnico consolidado.
* Contexto del entorno: características de la distribución actual.

### Persistencia portátil

Implementar:

* Detección del almacenamiento.
* Comprobación de permisos de escritura.
* Detección de desconexiones.
* Transacciones seguras.
* Copias de seguridad.
* Migraciones de esquema.
* Recuperación ante cierres inesperados.
* Protección contra corrupción de datos.
* Modo de memoria temporal si el almacenamiento no está disponible.

No asumir que todas las ISO permiten persistencia.

### Seguridad y privacidad

* No almacenar contraseñas, tokens ni claves privadas.
* Redactar datos sensibles de registros.
* Permitir eliminar sesiones y experiencias.
* Incorporar opciones de cifrado de la base de datos.
* Evitar guardar datos de terceros sin necesidad.
* Diferenciar experiencias observadas, soluciones propuestas y soluciones verificadas.

### Adaptación del modelo

En una etapa avanzada, estudiar técnicas de ajuste local como LoRA para entrenar modelos con ejemplos seleccionados y validados.
No implementar entrenamiento automático continuo en el MVP.
La memoria debe funcionar independientemente del modelo utilizado.

### Objetivo

MIIA SysToolkit debe convertirse progresivamente en un asistente técnico que acumula conocimiento operativo, recuerda experiencias anteriores y mejora la calidad de sus diagnósticos sin depender de servicios externos.
La persistencia debe ser un componente central de la arquitectura, no una funcionalidad agregada al final del desarrollo.

## 11. ORGANIZACIÓN DEL PROYECTO

Proponer una estructura modular similar a:

```
MIIA-SysToolkit/
├── core/
├── ai/
├── models/
│   ├── lite/
│   ├── medium/
│   └── advanced/
├── database/
│   ├── schemas/
│   ├── migrations/
│   └── backups/
├── memory/
│   ├── episodic/
│   ├── semantic/
│   └── retrieval/
├── knowledge/
├── adapters/
│   ├── linux/
│   ├── recovery/
│   └── windows/
├── scripts/
│   ├── hardware/
│   ├── storage/
│   ├── networking/
│   ├── security/
│   ├── administration/
│   └── recovery/
├── interface/
├── security/
├── reports/
├── logs/
├── config/
├── tests/
└── docs/
```

Podés mejorar esta estructura si encontrás una arquitectura más apropiada.

## 12. METODOLOGÍA DE DESARROLLO

No intentes desarrollar todo de una vez.
Quiero un desarrollo por etapas.

### Fase 1: Arquitectura

* Analizar requisitos.
* Definir componentes.
* Definir contratos entre módulos.
* Identificar limitaciones de Ventoy.
* Definir mecanismos de integración.
* Diseñar la base de datos.
* Definir el sistema de memoria.
* Documentar decisiones arquitectónicas.

### Fase 2: MVP

Implementar:

* Detección de distribución.
* Detección de hardware.
* Registro de herramientas.
* Ejecutor seguro.
* Interfaz de terminal.
* Primeros scripts de diagnóstico.
* SQLite.
* Registro de sesiones.
* Registro de ejecuciones.
* Generación de informes.

### Fase 3: Memoria persistente

* Implementar memory_manager.
* Implementar knowledge_manager.
* Guardar diagnósticos.
* Registrar feedback.
* Recuperar experiencias anteriores.
* Comprobar persistencia entre reinicios.
* Comprobar acceso desde distintas distribuciones.

### Fase 4: IA local

* Integrar llama.cpp.
* Descargar y administrar modelos GGUF.
* Implementar interpretación de lenguaje natural.
* Integrar el sistema de herramientas.
* Implementar RAG local.
* Validar acciones antes de ejecutarlas.

### Fase 5: Adaptadores

Incorporar progresivamente las distribuciones y entornos especializados.

### Fase 6: Ventoy y SSD

Preparar el despliegue portátil y comprobar la integración real en cada ISO.

### Fase 7: Seguridad y pruebas

Realizar pruebas de funcionamiento, aislamiento, permisos, errores, persistencia y operaciones destructivas.

### Fase 8: Evolución del aprendizaje

Investigar la posibilidad de ajustar modelos localmente con ejemplos validados mediante LoRA.

## 13. REGLAS DE TRABAJO

1. No inventes compatibilidad que no hayas comprobado.
2. No desarrolles funcionalidades ficticias.
3. No utilices dependencias innecesarias.
4. Prioriza código modular, mantenible y documentado.
5. Escribe comentarios técnicos útiles.
6. Cada módulo debe tener pruebas.
7. Documenta las limitaciones de cada distribución.
8. No ejecutes operaciones destructivas automáticamente.
9. No dependas de Internet para el funcionamiento normal.
10. No sacrifiques seguridad por comodidad.
11. No confundas memoria persistente con entrenamiento del modelo.
12. No guardes información sensible innecesaria.
13. Mantén la base de datos independiente de la distribución y del modelo de IA.
14. Documenta las decisiones arquitectónicas.
15. Evita implementar características avanzadas antes de validar el MVP.

Cuando necesites información actualizada sobre Ventoy, SQLite, llama.cpp, modelos GGUF o distribuciones, consulta su documentación oficial.

## 14. PRIMERA TAREA

Antes de escribir una gran cantidad de código:

1. Analiza todo el proyecto.
2. Propone una arquitectura técnica definitiva.
3. Identifica riesgos y limitaciones.
4. Define el MVP.
5. Diseña la estructura de directorios.
6. Define las interfaces entre módulos.
7. Diseña el esquema inicial de SQLite.
8. Define el ciclo de persistencia y recuperación de memoria.
9. Identifica las limitaciones reales de Ventoy.
10. Crea un roadmap realista.
11. Comienza implementando la Fase 1.

Quiero que tomes decisiones técnicas justificadas, señales los problemas antes de implementarlos y construyas un proyecto real, ejecutable y verificable.
No quiero que solamente me expliques cómo hacerlo: cuando la arquitectura esté definida, quiero que implementes los componentes progresivamente en el repositorio de trabajo.
Antes de modificar archivos existentes, inspeccioná su contenido y respetá el código que ya esté implementado.
El objetivo final es crear un asistente técnico portátil, inteligente, offline, multidistribución y seguro, capaz de aprovechar las herramientas especializadas de cada entorno arrancado desde Ventoy, conservar sus experiencias y construir progresivamente una base de conocimiento técnico propia.
