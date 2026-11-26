PRAGMA foreign_keys = ON;
-- Conventions: sys_id = 32-char lowercase hex TEXT; booleans = INTEGER 0/1;
-- timestamps = 'YYYY-MM-DD HH:MM:SS' (UTC); choice fields store codes (see sys_choice).

-- ================= METADATA =================
CREATE TABLE sys_db_object (
  name TEXT PRIMARY KEY, label TEXT NOT NULL,
  super_class TEXT REFERENCES sys_db_object(name),
  is_extendable INTEGER DEFAULT 1
);
CREATE TABLE sys_choice (
  tbl TEXT NOT NULL, element TEXT NOT NULL, value TEXT NOT NULL, label TEXT NOT NULL,
  sequence INTEGER DEFAULT 0, PRIMARY KEY (tbl, element, value)
);
CREATE TABLE cmdb_rel_type (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE,
  parent_descriptor TEXT NOT NULL, child_descriptor TEXT NOT NULL
);

-- ================= ORGANISATION =================
CREATE TABLE core_company (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, country TEXT, city TEXT, website TEXT,
  vendor INTEGER DEFAULT 0, manufacturer INTEGER DEFAULT 0, customer INTEGER DEFAULT 0,
  parent TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE cmn_location (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, full_name TEXT,
  location_type TEXT,                         -- country / city / data_centre / office / room
  street TEXT, city TEXT, state TEXT, zip TEXT, country TEXT,
  latitude REAL, longitude REAL, time_zone TEXT,
  parent  TEXT REFERENCES cmn_location(sys_id),
  company TEXT REFERENCES core_company(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE cmn_department (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, id TEXT, description TEXT,
  parent TEXT REFERENCES cmn_department(sys_id),
  company TEXT REFERENCES core_company(sys_id),
  dept_head TEXT REFERENCES sys_user(sys_id),
  business_unit TEXT,
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE cmn_cost_center (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, code TEXT,
  account_number TEXT, valid_from TEXT, valid_to TEXT,
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE sys_user (
  sys_id TEXT PRIMARY KEY, user_name TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  first_name TEXT, last_name TEXT, email TEXT, phone TEXT, title TEXT,
  employee_number TEXT, active INTEGER DEFAULT 1, last_login TEXT,
  manager TEXT REFERENCES sys_user(sys_id),
  department TEXT REFERENCES cmn_department(sys_id),
  location TEXT REFERENCES cmn_location(sys_id),
  company TEXT REFERENCES core_company(sys_id),
  cost_center TEXT REFERENCES cmn_cost_center(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE sys_user_group (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT, email TEXT,
  type TEXT, active INTEGER DEFAULT 1,           -- type: itil / support / approval
  parent  TEXT REFERENCES sys_user_group(sys_id),
  manager TEXT REFERENCES sys_user(sys_id),
  cost_center TEXT REFERENCES cmn_cost_center(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE sys_user_grmember (
  sys_id TEXT PRIMARY KEY,
  user TEXT NOT NULL REFERENCES sys_user(sys_id),
  "group" TEXT NOT NULL REFERENCES sys_user_group(sys_id),
  UNIQUE (user, "group")
);

-- ================= MODELS & SOFTWARE CATALOGUE =================
CREATE TABLE cmdb_model (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, model_number TEXT,
  model_category TEXT,                         -- Server / Switch / Firewall / Storage ...
  manufacturer TEXT REFERENCES core_company(sys_id),
  end_of_life TEXT, end_of_support TEXT,
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE cmdb_software_product_model (
  sys_id TEXT PRIMARY KEY, name TEXT NOT NULL, version TEXT, product_type TEXT,
  manufacturer TEXT REFERENCES core_company(sys_id),
  end_of_life TEXT, end_of_support TEXT,
  sys_created_on TEXT, sys_updated_on TEXT
);

-- ================= CI BASE =================
CREATE TABLE cmdb_ci (
  sys_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  sys_class_name TEXT NOT NULL REFERENCES sys_db_object(name),
  operational_status TEXT, install_status TEXT,
  environment TEXT, category TEXT, subcategory TEXT, short_description TEXT, comments TEXT,
  serial_number TEXT, asset_tag TEXT, correlation_id TEXT,
  ip_address TEXT, fqdn TEXT, mac_address TEXT, dns_domain TEXT,
  discovery_source TEXT, first_discovered TEXT, last_discovered TEXT,
  start_date TEXT, end_date TEXT, due TEXT, 
  assigned_to TEXT REFERENCES sys_user(sys_id),
  assignment_group TEXT REFERENCES sys_user_group(sys_id),
  support_group TEXT REFERENCES sys_user_group(sys_id),
  owned_by TEXT REFERENCES sys_user(sys_id),
  managed_by TEXT REFERENCES sys_user(sys_id),
  company TEXT REFERENCES core_company(sys_id),
  manufacturer TEXT REFERENCES core_company(sys_id),
  vendor TEXT REFERENCES core_company(sys_id),
  cost_center TEXT REFERENCES cmn_cost_center(sys_id),
  department TEXT REFERENCES cmn_department(sys_id),
  location TEXT REFERENCES cmn_location(sys_id),
  model_id TEXT REFERENCES cmdb_model(sys_id),
  sys_created_on TEXT, sys_created_by TEXT,
  sys_updated_on TEXT, sys_updated_by TEXT, sys_mod_count INTEGER DEFAULT 0
);
CREATE INDEX idx_ci_name ON cmdb_ci(name);
CREATE INDEX idx_ci_class ON cmdb_ci(sys_class_name);
CREATE INDEX idx_ci_status ON cmdb_ci(operational_status);
CREATE INDEX idx_ci_serial ON cmdb_ci(serial_number);

-- ================= HARDWARE =================
CREATE TABLE cmdb_ci_hardware (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  firmware_version TEXT, warranty_expiration TEXT, po_number TEXT);
CREATE TABLE cmdb_ci_computer (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id),
  os TEXT, os_version TEXT, os_service_pack TEXT, cpu_type TEXT, cpu_count INTEGER,
  cpu_core_count INTEGER, cpu_speed INTEGER, ram_mb INTEGER, disk_space_gb REAL,
  virtual INTEGER DEFAULT 0, host_name TEXT, default_gateway TEXT
);
CREATE TABLE cmdb_ci_server       (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_computer(sys_id));
CREATE TABLE cmdb_ci_linux_server (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id), kernel_release TEXT);
CREATE TABLE cmdb_ci_win_server   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id), domain TEXT);
CREATE TABLE cmdb_ci_unix_server  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id));
CREATE TABLE cmdb_ci_esx_server   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_server(sys_id), vcenter_ref TEXT);
CREATE TABLE cmdb_ci_netgear      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id), ports INTEGER);
CREATE TABLE cmdb_ci_ip_switch    (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_ip_router    (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_ip_firewall  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_lb           (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_netgear(sys_id));
CREATE TABLE cmdb_ci_storage_device (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id), capacity_gb REAL);
CREATE TABLE cmdb_ci_rack         (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_hardware(sys_id), rack_units INTEGER);

CREATE TABLE cmdb_ci_datacenter   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id), tier TEXT);

-- ================= COMPUTER SUB-COMPONENTS =================
CREATE TABLE cmdb_ci_network_adapter (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  netmask TEXT, speed_mbps INTEGER, duplex TEXT,
  cmdb_ci TEXT REFERENCES cmdb_ci(sys_id)
);
CREATE TABLE cmdb_ci_ip_address (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  ip_version INTEGER, subnet TEXT,
  nic TEXT REFERENCES cmdb_ci_network_adapter(sys_id)
);
CREATE TABLE cmdb_ci_file_system (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  mount_point TEXT, file_system_type TEXT, size_bytes INTEGER, used_bytes INTEGER,
  computer TEXT REFERENCES cmdb_ci_computer(sys_id)
);

-- ================= VIRTUALISATION / CLUSTER / CLOUD =================
CREATE TABLE cmdb_ci_vm_object   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id), object_id TEXT);
CREATE TABLE cmdb_ci_vm_instance (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_vm_object(sys_id),
  cpus INTEGER, memory_mb INTEGER, disks_size_gb REAL, state TEXT, guest_os TEXT, vm_instance_id TEXT);
CREATE TABLE cmdb_ci_vmware_instance (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_vm_instance(sys_id), vcenter_uuid TEXT);
CREATE TABLE cmdb_ci_cluster     (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id), cluster_type TEXT);
CREATE TABLE cmdb_ci_kubernetes_cluster (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_cluster(sys_id), k8s_version TEXT);
CREATE TABLE cmdb_ci_cloud_service_account (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id), account_id TEXT, provider TEXT);
CREATE TABLE cmdb_ci_cloud_database (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id), engine TEXT, region TEXT);

-- ================= APPLICATIONS =================
CREATE TABLE cmdb_ci_appl (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  version TEXT, tcp_port INTEGER, install_directory TEXT, running_process TEXT);
CREATE TABLE cmdb_ci_app_server        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id));
CREATE TABLE cmdb_ci_app_server_tomcat (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_app_server(sys_id), catalina_home TEXT);
CREATE TABLE cmdb_ci_app_server_jboss  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_app_server(sys_id));
CREATE TABLE cmdb_ci_web_server        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id));
CREATE TABLE cmdb_ci_db_instance       (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_appl(sys_id), instance_name TEXT);
CREATE TABLE cmdb_ci_db_postgresql_instance (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_mysql_instance      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_mssql_instance      (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_db_ora_instance        (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_db_instance(sys_id));
CREATE TABLE cmdb_ci_business_capability (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id));
CREATE TABLE cmdb_ci_business_app (
  sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  number TEXT, architecture_type TEXT, lifecycle_stage TEXT,
  it_application_owner TEXT REFERENCES sys_user(sys_id),
  business_owner TEXT REFERENCES sys_user(sys_id)
);
CREATE TABLE cmdb_sam_sw_install (
  sys_id TEXT PRIMARY KEY,
  installed_on TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  software_model TEXT REFERENCES cmdb_software_product_model(sys_id),
  display_name TEXT, version TEXT, install_date TEXT, last_scanned TEXT
);

-- ================= SERVICES (CSDM) =================
CREATE TABLE cmdb_ci_service (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci(sys_id),
  service_classification TEXT, business_criticality TEXT, used_for TEXT,
  busines_unit TEXT, service_level_requirement TEXT);
CREATE TABLE cmdb_ci_service_business   (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_auto       (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_technical  (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE cmdb_ci_service_discovered (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id));
CREATE TABLE service_offering (sys_id TEXT PRIMARY KEY REFERENCES cmdb_ci_service(sys_id),
  parent TEXT REFERENCES cmdb_ci_service(sys_id), schedule TEXT);

-- ================= RELATIONSHIPS =================
CREATE TABLE cmdb_rel_ci (
  sys_id TEXT PRIMARY KEY,
  parent TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  child  TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  type   TEXT NOT NULL REFERENCES cmdb_rel_type(sys_id),
  connection_strength TEXT, percent_outage REAL,
  sys_created_on TEXT, sys_updated_on TEXT,
  UNIQUE (parent, child, type)
);
CREATE INDEX idx_rel_parent ON cmdb_rel_ci(parent);
CREATE INDEX idx_rel_child  ON cmdb_rel_ci(child);
CREATE TABLE svc_ci_assoc (
  sys_id TEXT PRIMARY KEY,
  service_id TEXT NOT NULL REFERENCES cmdb_ci_service(sys_id),
  ci_id TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  UNIQUE (service_id, ci_id)
);

-- ================= ASSET & CONTRACT =================
CREATE TABLE alm_asset (
  sys_id TEXT PRIMARY KEY, display_name TEXT, asset_tag TEXT UNIQUE, serial_number TEXT,
  sys_class_name TEXT DEFAULT 'alm_hardware',
  ci TEXT REFERENCES cmdb_ci(sys_id), model TEXT REFERENCES cmdb_model(sys_id),
  install_status TEXT, purchase_date TEXT, warranty_expiration TEXT, cost REAL, 
  po_number TEXT, vendor TEXT REFERENCES core_company(sys_id),
  assigned_to TEXT REFERENCES sys_user(sys_id),
  location TEXT REFERENCES cmn_location(sys_id),
  cost_center TEXT REFERENCES cmn_cost_center(sys_id)
);
CREATE TABLE ast_contract (
  sys_id TEXT PRIMARY KEY, number TEXT UNIQUE, short_description TEXT,
  contract_type TEXT,                         -- warranty / maintenance / lease / license
  state TEXT, starts TEXT, ends TEXT, cost REAL,
  vendor TEXT REFERENCES core_company(sys_id)
);
CREATE TABLE ast_contract_asset (
  sys_id TEXT PRIMARY KEY,
  contract TEXT NOT NULL REFERENCES ast_contract(sys_id),
  asset TEXT NOT NULL REFERENCES alm_asset(sys_id),
  UNIQUE (contract, asset)
);

-- ================= ITSM (TASK HIERARCHY) =================
CREATE TABLE task (
  sys_id TEXT PRIMARY KEY, number TEXT UNIQUE NOT NULL,
  sys_class_name TEXT NOT NULL,               -- incident / change_request / problem
  short_description TEXT, description TEXT,
  state TEXT, priority TEXT, urgency TEXT, impact TEXT,
  opened_at TEXT, closed_at TEXT,
  opened_by   TEXT REFERENCES sys_user(sys_id),
  assigned_to TEXT REFERENCES sys_user(sys_id),
  assignment_group TEXT REFERENCES sys_user_group(sys_id),
  cmdb_ci TEXT REFERENCES cmdb_ci(sys_id),
  business_service TEXT REFERENCES cmdb_ci_service(sys_id),
  sys_created_on TEXT, sys_updated_on TEXT
);
CREATE TABLE problem (sys_id TEXT PRIMARY KEY REFERENCES task(sys_id),
  known_error INTEGER DEFAULT 0, root_cause TEXT, workaround TEXT);
CREATE TABLE change_request (sys_id TEXT PRIMARY KEY REFERENCES task(sys_id),
  type TEXT, risk TEXT, start_date TEXT, end_date TEXT, 
  justification TEXT, backout_plan TEXT, approval TEXT);
CREATE TABLE incident (sys_id TEXT PRIMARY KEY REFERENCES task(sys_id),
  caller_id TEXT REFERENCES sys_user(sys_id), category TEXT, subcategory TEXT,
  resolved_at TEXT, close_code TEXT, close_notes TEXT,
  problem_id TEXT REFERENCES problem(sys_id),
  caused_by TEXT REFERENCES change_request(sys_id));
CREATE TABLE task_ci (                         -- "affected CIs" many-to-many
  sys_id TEXT PRIMARY KEY,
  task TEXT NOT NULL REFERENCES task(sys_id),
  ci_item TEXT NOT NULL REFERENCES cmdb_ci(sys_id),
  UNIQUE (task, ci_item)
);