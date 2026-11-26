PRAGMA foreign_keys = ON;

-- ============ METADATA ============
CREATE TABLE sys_db_object (            -- class hierarchy (drives label lineage)
  name        TEXT PRIMARY KEY,         -- e.g. cmdb_ci_linux_server
  label       TEXT NOT NULL,            -- e.g. LinuxServer
  super_class TEXT REFERENCES sys_db_object(name)
);

CREATE TABLE sys_choice (               -- codes -> labels for choice fields
  tbl     TEXT NOT NULL,
  element TEXT NOT NULL,                -- field name
  value   TEXT NOT NULL,                -- stored code
  label   TEXT NOT NULL,
  PRIMARY KEY (tbl, element, value)
);

CREATE TABLE cmdb_rel_type (
  sys_id            TEXT PRIMARY KEY,
  name              TEXT NOT NULL UNIQUE,   -- 'Runs on::Runs'
  parent_descriptor TEXT NOT NULL,          -- 'Runs on'
  child_descriptor  TEXT NOT NULL           -- 'Runs'
);

-- ============ ORGANISATION & SUPPORT ============
CREATE TABLE core_company (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT,
  vendor INTEGER DEFAULT 0, manufacturer INTEGER DEFAULT 0, customer INTEGER DEFAULT 0,
  parent TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE cmn_location (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, street TEXT, city TEXT, state TEXT,
  country TEXT, latitude REAL, longitude REAL,
  parent  TEXT REFERENCES cmn_location(sys_id),
  company TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE cmn_department (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL,
  parent    TEXT REFERENCES cmn_department(sys_id),
  company   TEXT REFERENCES core_company(sys_id),
  dept_head TEXT,                              -- FK to sys_user added below via UPDATE order
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE cmn_cost_center (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL,
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE sys_user (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, user_name TEXT UNIQUE, email TEXT,
  title TEXT, active INTEGER DEFAULT 1,
  manager    TEXT REFERENCES sys_user(sys_id),
  department TEXT REFERENCES cmn_department(sys_id),
  location   TEXT REFERENCES cmn_location(sys_id),
  company    TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE sys_user_group (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT, active INTEGER DEFAULT 1,
  parent  TEXT REFERENCES sys_user_group(sys_id),
  manager TEXT REFERENCES sys_user(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);

CREATE TABLE sys_user_grmember (          -- association: User -> Group
  sys_id TEXT PRIMARY KEY,
  user   TEXT NOT NULL REFERENCES sys_user(sys_id),
  "group" TEXT NOT NULL REFERENCES sys_user_group(sys_id),
  UNIQUE (user, "group")
);

CREATE TABLE cmdb_model (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, model_number TEXT,
  manufacturer TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);

-- ============ CI BASE ============
CREATE TABLE cmdb_ci (
  sys_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  sys_class_name TEXT NOT NULL REFERENCES sys_db_object(name),
  operational_status TEXT,               -- code, see sys_choice (1=Operational,2=Non-Operational,3=Repair in Progress,6=Retired)
  install_status     TEXT,               -- code (1=Installed,7=Retired,...)
  environment TEXT, category TEXT, short_description TEXT,
  serial_number TEXT, asset_tag TEXT,
  ip_address TEXT, fqdn TEXT, mac_address TEXT,
  discovery_source TEXT, last_discovered TEXT,
  -- reference fields -> become edges
  assigned_to      TEXT REFERENCES sys_user(sys_id),
  assignment_group TEXT REFERENCES sys_user_group(sys_id),
  support_group    TEXT REFERENCES sys_user_group(sys_id),
  owned_by         TEXT REFERENCES sys_user(sys_id),
  managed_by       TEXT REFERENCES sys_user(sys_id),
  company          TEXT REFERENCES core_company(sys_id),
  manufacturer     TEXT REFERENCES core_company(sys_id),
  vendor           TEXT REFERENCES core_company(sys_id),
  cost_center      TEXT REFERENCES cmn_cost_center(sys_id),
  department       TEXT REFERENCES cmn_department(sys_id),
  location         TEXT REFERENCES cmn_location(sys_id),
  model_id         TEXT REFERENCES cmdb_model(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE INDEX idx_ci_name  ON cmdb_ci(name);
CREATE INDEX idx_ci_class ON cmdb_ci(sys_class_name);

-- ============ HARDWARE ============
CREATE TABLE cmdb_ci_hardware (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));

CREATE TABLE cmdb_ci_computer (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id),
  os TEXT, os_version TEXT, cpu_count INTEGER, cpu_core_count INTEGER,
  ram_mb INTEGER, disk_space_gb REAL, virtual INTEGER DEFAULT 0
);
CREATE TABLE cmdb_ci_server      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_computer(sys_id));
CREATE TABLE cmdb_ci_linux_server(sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id));
CREATE TABLE cmdb_ci_win_server  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id));
CREATE TABLE cmdb_ci_unix_server (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id));
CREATE TABLE cmdb_ci_esx_server  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id));

CREATE TABLE cmdb_ci_netgear     (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id));
CREATE TABLE cmdb_ci_ip_switch   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_ip_router   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_ip_firewall (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_lb          (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_storage_device (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id));
CREATE TABLE cmdb_ci_rack        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id));

-- ============ NETWORK ============
CREATE TABLE cmdb_ci_network_adapter (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  netmask TEXT,
  cmdb_ci TEXT REFERENCES cmdb_ci(sys_id)          -- host the NIC belongs to
);
CREATE TABLE cmdb_ci_ip_address (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  ip_version INTEGER,
  nic TEXT REFERENCES cmdb_ci_network_adapter(sys_id)
);

-- ============ VIRTUALISATION / CLUSTERS / CLOUD ============
CREATE TABLE cmdb_ci_vm_object   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));
CREATE TABLE cmdb_ci_vm_instance (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_vm_object(sys_id),
  cpus INTEGER, memory_mb INTEGER, state TEXT
);
CREATE TABLE cmdb_ci_vmware_instance (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_vm_instance(sys_id));
CREATE TABLE cmdb_ci_cluster            (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));
CREATE TABLE cmdb_ci_kubernetes_cluster (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_cluster(sys_id));
CREATE TABLE cmdb_ci_cloud_service_account (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));

-- ============ APPLICATIONS ============
CREATE TABLE cmdb_ci_appl (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  version TEXT, tcp_port INTEGER, install_directory TEXT
);
CREATE TABLE cmdb_ci_app_server        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id));
CREATE TABLE cmdb_ci_app_server_tomcat (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_app_server(sys_id));
CREATE TABLE cmdb_ci_web_server        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id));
CREATE TABLE cmdb_ci_db_instance       (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id));
CREATE TABLE cmdb_ci_db_postgresql_instance (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_mysql_instance      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_mssql_instance      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_ora_instance        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));

CREATE TABLE cmdb_ci_business_app (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  number TEXT, architecture_type TEXT,
  it_application_owner TEXT REFERENCES sys_user(sys_id)
);
CREATE TABLE cmdb_ci_business_capability (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));

-- ============ SERVICES (CSDM) ============
CREATE TABLE cmdb_ci_service (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  service_classification TEXT, business_criticality TEXT, used_for TEXT
);
CREATE TABLE cmdb_ci_service_business   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_auto       (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_technical  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_discovered (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE service_offering (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id),
  parent TEXT REFERENCES cmdb_ci_service(sys_id)      -- OFFERING_OF -> business service
);

-- ============ RELATIONSHIPS ============
CREATE TABLE cmdb_rel_ci (
  sys_id TEXT PRIMARY KEY,
  parent TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  child  TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  type   TEXT NOT NULL REFERENCES cmdb_rel_type(sys_id),
  sys_created_on TEXT,
  UNIQUE (parent, child, type)
);
CREATE INDEX idx_rel_parent ON cmdb_rel_ci(parent);
CREATE INDEX idx_rel_child  ON cmdb_rel_ci(child);

CREATE TABLE svc_ci_assoc (               -- association: Service -> CI
  sys_id TEXT PRIMARY KEY,
  service_id TEXT NOT NULL REFERENCES cmdb_ci_service(sys_id),
  ci_id      TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  UNIQUE (service_id, ci_id)
);