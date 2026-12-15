# GitHub Upload Steps

```bash
cd network-metrics-analysis-github-ready
git init
git add .
git commit -m "Initial GitHub-ready network monitoring project"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPOSITORY_NAME.git
git push -u origin main
```

Before pushing, check that generated private data is not included:

```bash
git status
git ls-files | grep -E "(discovered_devices|network_metrics|alerts|topology\.json)"
```

Only files inside `examples/sample_outputs/` should contain sample outputs.
