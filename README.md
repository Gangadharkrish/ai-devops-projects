# AI DevOps Projects

Hands-on AI DevOps projects, built while following the
[AI DevOps Projects](https://www.youtube.com/playlist?list=PLdpzxOOAlwvIJPKHM0t-6SC21CzqYtheY)
course by Abhishek Veeramalla. Each project uses AI (LLMs and agents) to solve a real DevOps problem.

## Projects

| # | Project | Video | Status |
|---|---|---|---|
| 1 | [Kubernetes AI Troubleshooting Agent](01-k8s-troubleshooting-agent/) | [Watch](https://www.youtube.com/watch?v=makkzw8s__s) | In progress |
| 2 | AI Cloud Cost Detective ([upstream repo](https://github.com/iam-veeramalla/AI-Cloud-Cost-Detective)) | [Watch](https://www.youtube.com/watch?v=hUyXN3MJwa8) | Planned |
| 3 | AI DevOps Teammate (MCP + RAG + Skills) | [Watch](https://www.youtube.com/watch?v=pJf2AOJQleM) | Planned |
| 4 | [AI Kubernetes Upgrades](04-k8s-upgrades/) | [Watch](https://www.youtube.com/watch?v=seRNwDaJifA) | Planned |
| 5 | Terraform Drift Detector | [Watch](https://www.youtube.com/watch?v=6mvBMLWRPGs) | Planned |
| 6 | AI DevSecOps on every pull request | [Watch](https://www.youtube.com/watch?v=D36ZkJ-sKyQ) | Planned |

## How this repo differs from the originals

- **No InsForge:** the backend is self-hosted (FastAPI + SQLite + Server-Sent Events), and apps are deployed to a Kubernetes (kind) cluster.
- **LLM:** OpenRouter free models (`:free`), with the key read from the `OPENROUTER_API_KEY` environment variable.
- **Environment:** heavy work (Docker, Kubernetes) runs in GitHub Codespaces.

## Secrets

Never commit API keys. Locally use environment variables or a `.env` file (ignored by Git).
In Codespaces use **Settings → Codespaces → Secrets**, and in Kubernetes use a `Secret`.

## Credits and license

Projects 1 and 4 are based on Abhishek Veeramalla's repositories, which are licensed under Apache-2.0.
Each folder keeps the original `LICENSE` and lists what was changed. Project 2's upstream repo has no
license, so it is linked rather than copied; this repo's version will be written from scratch.
