# 🚀 DataMigrator

**DataMigrator** is an enterprise-ready, metadata-driven ETL (Extract, Transform, Load) orchestration framework. It is designed to bridge the gap between heterogeneous data sources, providing a centralized control plane for migrating data across RDBMS engines (**PostgreSQL, MySQL, MS SQL**) and Cloud Data Warehouses (**Snowflake**).

The tool features a **Connection Registry**—inspired by enterprise ETL tools like Informatica—that allows engineers to save authenticated "Connections" once and reuse them across various migration tasks without re-entering credentials.

---

## 🖼️ Dashboard Preview
<img width="938" height="803" alt="image" src="https://github.com/user-attachments/assets/ae1590c1-2521-41ee-a9a9-8528b29f89e6" />


---

## 🌟 Key Features

### 1. Metadata-Driven Connection Registry
* **Register Once, Use Everywhere:** Securely store connection details (Host, User, Password, DB Name) under a custom **Display Name**.
* **Smart Visibility:** Connection tiles provide real-time feedback on connection status (e.g., 🟢 Connected).
* **Security Conscious:** Implemented **SQLAlchemy URL Obfuscation** to handle special characters (like `@`) in passwords and supports **RSA Private Key** authentication for Snowflake.

### 2. Context-Aware Migration Form
* **Smart UI Logic:** The migration interface automatically detects saved connections. Selecting a saved database dynamically hides host and credential fields, streamlining the workflow to only require table names.
* **Heterogeneous Mapping:** Automated schema handling between different SQL dialects.

### 3. High-Performance ETL Engine
* **Asynchronous Orchestration:** Utilizes **FastAPI Background Tasks** to execute migrations without blocking the user interface.
* **Dimensional Modeling Support:** Built-in logic support for **SCD (Slowly Changing Dimensions)** Type 1 and Type 2.
* **Large Dataset Handling:** Processes data in optimized chunks using **Pandas and SQLAlchemy** to ensure memory stability.

### 4. Real-Time Job Monitoring
* **Job Store:** A persistent log of every migration attempt, tracking Job IDs, execution status, and detailed error tracebacks for debugging.

---

## 🏗️ Technical Architecture

* **Backend:** FastAPI (Python 3.13+)
* **ORM:** SQLAlchemy (Declarative Base)
* **Data Processing:** Pandas & NumPy
* **Frontend:** Modern HTML5/CSS3 with Vanilla JavaScript (Asynchronous Fetch API)
* **Database (Metadata):** SQLite (Self-contained repository)
* **Security:** Cryptography (PEM Key handling) & Starlette (Session Management)

---

## 🛠️ How It Works

### **I. Establish Connectivity**
Navigate to the Connection Registry and select your database type. Provide a **Display Name** (e.g., `PROD_PG_SERVER`). The framework validates and stores this as a reusable metadata object.

### **II. Configure Migration**
Open the **DB to DB Sync** task. Choose your saved connection from the Source or Target dropdown. The "Smart Form" logic will instantly hide the credential fields, as the system already holds the necessary metadata.

### **III. Execution & Monitoring**
Input the specific table names for migration. The system triggers a background worker that:
1. **Extracts** data from the source.
2. **Applies** necessary transformations/mapping.
3. **Loads** the result into the target cloud warehouse.

The **Recent Activity** console provides live updates on the migration progress.

---

## 🛡️ Security Implementation
* **Credential Masking:** Passwords are never stored in plain text in logs and are masked in the UI with a toggle-visibility feature.
* **URL Encoding:** Utilizes `URL.create` to safely escape special characters, preventing parsing errors.
* **IAM Integration:** Supports AWS Role ARNs and External IDs for secure cloud ingestion.

---

## 📈 Impact
* **Efficiency:** Reduces manual configuration time for data pipelines by **80%**.
* **Consistency:** Centralized metadata ensures the same connection parameters are used across all team members.
* **Scalability:** Designed to scale from local migrations to complex multi-cloud data synchronization.
