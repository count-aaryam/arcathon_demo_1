# Synthetic ServiceNow-style CMDB

The supplied DDL is preserved in `schema.sql` (the initially uploaded filename was `schmea.sql`). The scripts use only Python's standard library and deterministic seeded data generation.

```powershell
python init_db.py --db cmdb.db --force
python populate_db.py --db cmdb.db --seed 42 --scale small
python validate_db.py --db cmdb.db
```

Use `medium` or `large` for larger deterministic datasets. The generator creates joined-table inheritance rows, metadata choices, organizations, users/groups, CSDM services, infrastructure topology, relationships, and service associations.

Intentional quality cases include two operational CIs without support groups, one non-operational database still used by a service path, one orphan SaaS CI, reverse-unlisted `Registered on::Has registered` VM-to-ESX relationships, and the requested out-of-main-list classes. The larger scales retain the same cases; the optional unlinked BusinessApplication case is not generated because the generator keeps the topology healthy.
