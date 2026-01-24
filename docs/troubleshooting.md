# Troubleshooting

## DSN not set
Set:
```bash
export DIE_DSN="postgresql://user:pass@localhost:5432/db"
```

## Permission errors
Ensure the configured user can create schemas/tables:
```sql
GRANT CREATE ON DATABASE yourdb TO youruser;
```

## pg_stats appears empty
Run:
```sql
ANALYZE;
```

## Port 8080 already in use
Use a different port:
```bash
die serve --port 8090
```
