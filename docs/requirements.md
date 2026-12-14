**English** · [Español](requirements.es.md)

# Original project requirements

> This is the user's original request, saved on 2026-12-08. The original is in Spanish ([requirements.es.md](requirements.es.md)); this is a translation. It overrides everything else as to **what** to build. The **how** is in `architecture.md` and `adr/`.
>
> **Watch the phase numbering.** `roadmap.md` numbered them differently: the roadmap's "Phase 3: Local AI" corresponds to Phase 4 of this request, and this request's "Phase 3: Persistent memory" is not in the roadmap. Besides, the MVP (Phase 2) asked for SQLite, a session log and an execution log, and the current code does not use SQLite.

---

PROJECT: MIIA SysToolkit
A portable platform for technical assistance, system administration, diagnosis and recovery using local AI

I want to develop an open source software project called MIIA SysToolkit.
I need you to work as a senior software architect, an engineer specialized in Linux, DevOps, cybersecurity, automation, databases and local artificial intelligence.
Your goal is to design and develop the project from scratch, prioritizing a modular, secure, extensible and multi-distro architecture.
I do not want a disorganized collection of scripts. I want to build a professional platform.

## 1. GENERAL CONCEPT

MIIA SysToolkit will be a portable technical assistance environment that runs from an external SSD.
It will use Ventoy to boot different Linux distributions and specialized images.
The user will be able to boot a distribution, start MIIA and describe in natural language what they need to do.
The AI will analyze the environment, detect the available tools, select the appropriate scripts and assist the user from the corresponding terminal.

Example:
The user boots Kali Linux and types:
"I need to check the security of a local network".
MIIA must:

* Detect that it is running on Kali Linux.
* Identify hardware, network interfaces and permissions.
* Check which tools are available.
* Recognize whether Nmap and other utilities are installed.
* Select the appropriate tools.
* Prepare the necessary commands and scripts.
* Request authorization before running sensitive operations.
* Run the permitted operations.
* Analyze the results.
* Look up related previous experiences.
* Save the diagnosis and the results.
* Generate a technical report.

If the user reboots into Arch Linux, MIIA must recognize the new environment, adapt its operations and recover the persistent memory from the SSD.
Important: Ventoy boots the ISO images, but it does not automatically run external applications inside all of them. Design specific integration mechanisms for each environment. Do not assume that a single executable will work on every ISO.

## 2. TECHNOLOGIES

Use the following technologies:

### Python

Main language for:

* The application core.
* The intelligent agent.
* Environment detection.
* Module management.
* Task planning.
* The permission system.
* Memory management.
* Database access.
* Report generation.
* Tool management.

### Bash

For:

* Diagnostic scripts.
* System administration.
* Automation.
* Recovery.
* Package management.
* Audits.
* Distribution-specific operations.

### C++ (optional)

For components that need higher performance or low-level integration.
Do not add unnecessary complexity. Python and Bash will be enough for the first MVP.

### Database

Initially use:

* SQLite as the main database.
* Python sqlite3 for the integration.
* JSON for configuration and data exchange.
* JSONL for structured logs where appropriate.

Evaluate a local vector database and embeddings for semantic search in future versions.

### Local artificial intelligence

Use:

* llama.cpp as the local inference engine.
* Quantized GGUF models.
* The Qwen family as the initial candidate.
* Automatic model selection according to the available RAM, CPU and GPU.

The platform must work completely offline, without depending on external APIs, cloud services or subscriptions.
The AI must not run arbitrary commands. It must interpret requests and produce structured actions that the system validates before running them.

## 3. MULTI-DISTRO ARCHITECTURE

Design a common core and independent adapters.

Target distributions:

* Arch Linux.
* Kali Linux.
* Fedora.
* Ubuntu.
* Linux Mint.
* Rocky Linux.
* Tails.

Specialized environments:

* Clonezilla.
* GParted Live.
* Hiren's BootCD PE.
* SystemRescue.

Each adapter must detect:

* Distribution and version.
* Kernel and architecture.
* Whether it is an installed or a Live system.
* Persistence availability.
* Package manager.
* Available tools.
* Current permissions.
* Available hardware and resources.
* Access to the external SSD.
* Write availability on the persistent storage.

Do not identify capabilities solely by the distribution name: check which tools and services are actually present.
When an environment does not allow running MIIA directly, offer a compatible assistance mode or explain its limitations.
Especially respect Tails' security and persistence restrictions.

## 4. ARTIFICIAL INTELLIGENCE

Create a local agent able to:

1. Interpret natural-language requests.
2. Detect what problem the user wants to solve.
3. Look up the environment's capabilities.
4. Retrieve previous experiences and knowledge.
5. Select tools.
6. Draw up an execution plan.
7. Request confirmations.
8. Run authorized scripts.
9. Interpret results.
10. Recommend solutions.
11. Record new experiences.
12. Generate reports.

The AI must work through registered tools and structured contracts.
Initially design these components:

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

Implement an interface between the model and the scripts through structured intents, for example:

* storage.health_check
* network.interface_diagnostic
* system.hardware_report
* security.firewall_status

Never directly run text generated by the model as if it were a terminal command.
Memory must provide relevant context to the AI, without automatically modifying its parameters.

## 5. SECURITY

Security is a fundamental requirement.
Implement:

* An allowlist of scripts and operations.
* Strict argument validation.
* Running without elevated privileges by default.
* Explicit authorization requests for modifications.
* Protection against command injection.
* A ban on eval and on arbitrary execution of the model's text.
* Operation logging.
* Execution reports.
* Protection of sensitive data.
* Safe handling of paths and files.
* Detection of destructive operations.

Partitioning, formatting, deleting and disk-modifying operations must be disabled by default and require additional confirmations.
The AI must never decide on its own to delete, format or modify disks.
Results from files, logs and commands must be considered untrusted data.
The database must not store passwords, tokens, private keys or unnecessary sensitive information.
Implement mechanisms to redact sensitive data before saving logs.

## 6. TOOL SYSTEM

Create independent modules:

### Hardware

* System information.
* CPU and memory.
* GPU.
* Temperatures.
* PCI and USB devices.

### Storage

* Disk status.
* SMART.
* Available space.
* Partitions.
* File diagnosis.
* Backups.

### Networking

* Interfaces.
* DNS.
* Connectivity.
* Ports.
* Network diagnosis.
* Authorized auditing.

### Security

* Firewall.
* Exposed services.
* Permissions.
* Updates.
* Local audits.

### Administration

* Services.
* Processes.
* Logs.
* Packages.
* Users.
* Performance.

### Recovery

* Disk diagnosis.
* File recovery.
* Image verification.
* Integration with Clonezilla, GParted and SystemRescue.

Each tool must have:

* A unique identifier.
* A name.
* A description.
* Dependencies.
* Requirements.
* Compatible distributions.
* A risk level.
* Required permissions.
* Accepted arguments.
* An output format.
* Automated tests.

## 7. HARDWARE AND MODELS

The project must adapt to computers of different capabilities.
Create profiles:

* Lite: modest computers.
* Medium: mid-range computers.
* Advanced: modern computers.

Detect available RAM, CPU, architecture and GPU acceleration.
Automatically select a compatible GGUF model, without assuming every computer can run large models.
Prioritize the CPU as the compatibility mechanism and allow GPU acceleration when supported.
Models must be stored on the external SSD, but allow using locally installed models where appropriate.
The base diagnostic system must keep working even if no AI model is available.
Persistent memory must not depend on the model used. If MIIA changes models, it must keep its history and knowledge.

## 8. PORTABLE SSD AND VENTOY

The project will be designed to work from a large external SSD.
Ventoy will be the boot manager for the ISOs.
Organize the storage to include:

* ISO images.
* The MIIA core.
* GGUF models.
* Scripts.
* Adapters.
* Configuration.
* The database.
* Persistent memory.
* A knowledge library.
* Reports.
* Logs.
* Documentation.
* Tests.

Do not assume every ISO can access Ventoy's data partition the same way.
Study Ventoy's persistence options, access paths and specific integration mechanisms.
Avoid depending on a permanent installation on the user's computer.
The database must be usable from different compatible distributions without losing information or causing corruption.
Implement locking mechanisms, transactions and disconnection detection.
Evaluate whether SQLite is enough for the expected access and document its limitations when several environments try to access the same storage.

## 9. INTERFACE

Develop a dedicated terminal interface.
Conceptual example:

```
MIIA SysToolkit v0.1
[+] System detected: Kali Linux
[+] Kernel: detected
[+] CPU: detected
[+] RAM: detected
[+] Available tools: 24
[+] Local AI: available
[+] Database: connected
[+] Persistent memory: available
[+] Status: operational

MIIA:
What do you need to do?

User:
I want to diagnose the storage.

MIIA:
I am going to check the connected disks, their partitions and their SMART status.
I found a previous diagnosis related to a similar problem.
Do you want me to use it as a reference?
```

The interface must allow:

* Conversation with the AI.
* Expert mode with manual selection.
* Viewing the available tools.
* Following operations.
* Reports.
* History.
* Looking up previous experiences.
* Memory management.
* Viewing the persistence status.

The platform must be usable without AI.

## 10. DATABASE, PERSISTENT MEMORY AND LEARNING

This component is fundamental to the project.
I do not want MIIA to lose all its experiences when a session closes or the computer reboots.
The AI must have persistent memory and the ability to retrieve knowledge from previous experiences.
Clearly distinguish inference, memory and training.
The GGUF model used with llama.cpp performs inference. Saving conversations does not automatically modify its parameters.
Initial learning will happen through persistent memory, knowledge retrieval and experience validation.

### Technologies

* SQLite.
* Python sqlite3.
* JSON.
* JSONL.
* Local embeddings.
* RAG.
* A local vector database in future versions, if needed.

### Modules

Develop:

* database_manager.py
* memory_manager.py
* knowledge_manager.py
* experience_collector.py
* feedback_manager.py
* retrieval_engine.py
* database_migrations.py

### Information that must persist

* Session history.
* Distributions used.
* Detected hardware.
* Available tools.
* Diagnoses performed.
* Scripts run.
* Results obtained.
* Errors detected.
* Proposed solutions.
* Solutions confirmed as effective.
* User corrections.
* Incorporated technical documentation.
* Model and module versions.
* Date and context of operations.

### Initial table design

Evaluate and implement a relational schema covering:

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

Establish primary keys, relationships, indexes, constraints and schema migrations.

### Learning cycle

1. Record an experience.
2. Identify the problem.
3. Record the environment and its characteristics.
4. Record the tools used.
5. Store the results.
6. Propose a solution.
7. Request feedback from the user where appropriate.
8. Classify the experience by its reliability.
9. Add verified solutions to the knowledge base.
10. Retrieve relevant experiences in future sessions.

Do not automatically add any AI-generated answer or any terminal output as reliable knowledge.
Distinguish between:

* Observed experience.
* Proposed diagnosis.
* Recommended solution.
* Executed solution.
* Verified solution.
* Rejected solution.

The AI must be able to learn from user corrections and real results, without turning incorrect information into validated knowledge.

### Memory shared across distributions

The database must be on the external SSD and independent of the distribution being run.
If the user uses Kali, saves an experience, reboots and then boots Arch Linux, MIIA must recover the previous memory.
Separate:

* Session memory: temporary context.
* Episodic memory: previous experiences.
* Semantic memory: consolidated technical knowledge.
* Environment context: characteristics of the current distribution.

### Portable persistence

Implement:

* Storage detection.
* Write permission checks.
* Disconnection detection.
* Safe transactions.
* Backups.
* Schema migrations.
* Recovery from unexpected shutdowns.
* Protection against data corruption.
* A temporary memory mode if storage is unavailable.

Do not assume every ISO allows persistence.

### Security and privacy

* Do not store passwords, tokens or private keys.
* Redact sensitive data from logs.
* Allow deleting sessions and experiences.
* Add database encryption options.
* Avoid saving third-party data unnecessarily.
* Distinguish observed experiences, proposed solutions and verified solutions.

### Model adaptation

At an advanced stage, study local fine-tuning techniques such as LoRA to train models with selected and validated examples.
Do not implement continuous automatic training in the MVP.
Memory must work independently of the model used.

### Goal

MIIA SysToolkit must progressively become a technical assistant that accumulates operational knowledge, remembers previous experiences and improves the quality of its diagnoses without depending on external services.
Persistence must be a central component of the architecture, not a feature added at the end of development.

## 11. PROJECT ORGANIZATION

Propose a modular structure similar to:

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

You can improve this structure if you find a more appropriate architecture.

## 12. DEVELOPMENT METHODOLOGY

Do not try to develop everything at once.
I want development in stages.

### Phase 1: Architecture

* Analyze requirements.
* Define components.
* Define contracts between modules.
* Identify Ventoy's limitations.
* Define integration mechanisms.
* Design the database.
* Define the memory system.
* Document architectural decisions.

### Phase 2: MVP

Implement:

* Distribution detection.
* Hardware detection.
* Tool registry.
* Safe executor.
* Terminal interface.
* First diagnostic scripts.
* SQLite.
* Session log.
* Execution log.
* Report generation.

### Phase 3: Persistent memory

* Implement memory_manager.
* Implement knowledge_manager.
* Save diagnoses.
* Record feedback.
* Retrieve previous experiences.
* Check persistence across reboots.
* Check access from different distributions.

### Phase 4: Local AI

* Integrate llama.cpp.
* Download and manage GGUF models.
* Implement natural-language interpretation.
* Integrate the tool system.
* Implement local RAG.
* Validate actions before running them.

### Phase 5: Adapters

Progressively add the distributions and specialized environments.

### Phase 6: Ventoy and SSD

Prepare the portable deployment and check the real integration on each ISO.

### Phase 7: Security and testing

Test functionality, isolation, permissions, errors, persistence and destructive operations.

### Phase 8: Learning evolution

Research the possibility of fine-tuning models locally with validated examples using LoRA.

## 13. WORKING RULES

1. Do not invent compatibility you have not checked.
2. Do not develop fictitious features.
3. Do not use unnecessary dependencies.
4. Prioritize modular, maintainable and documented code.
5. Write useful technical comments.
6. Every module must have tests.
7. Document each distribution's limitations.
8. Do not run destructive operations automatically.
9. Do not depend on the Internet for normal operation.
10. Do not sacrifice security for convenience.
11. Do not confuse persistent memory with model training.
12. Do not store unnecessary sensitive information.
13. Keep the database independent of the distribution and of the AI model.
14. Document architectural decisions.
15. Avoid implementing advanced features before validating the MVP.

When you need up-to-date information about Ventoy, SQLite, llama.cpp, GGUF models or distributions, check their official documentation.

## 14. FIRST TASK

Before writing a large amount of code:

1. Analyze the whole project.
2. Propose a final technical architecture.
3. Identify risks and limitations.
4. Define the MVP.
5. Design the directory structure.
6. Define the interfaces between modules.
7. Design the initial SQLite schema.
8. Define the memory persistence and retrieval cycle.
9. Identify Ventoy's real limitations.
10. Create a realistic roadmap.
11. Start by implementing Phase 1.

I want you to make justified technical decisions, point out problems before implementing them and build a real, runnable and verifiable project.
I do not want you to only explain how to do it: once the architecture is defined, I want you to implement the components progressively in the working repository.
Before modifying existing files, inspect their contents and respect the code that is already implemented.
The final goal is to create a portable, intelligent, offline, multi-distro and secure technical assistant, able to make use of the specialized tools of each environment booted from Ventoy, keep its experiences and progressively build its own technical knowledge base.
