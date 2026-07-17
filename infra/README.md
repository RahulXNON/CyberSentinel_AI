# Infrastructure

The Docker Compose stack moved to the repository root (`docker-compose.yml`)
so that Compose finds the root `.env` file automatically. Run everything with:

```powershell
docker compose up -d --build
```

This directory is reserved for future infrastructure-as-code (Terraform,
Kubernetes manifests, etc.).
