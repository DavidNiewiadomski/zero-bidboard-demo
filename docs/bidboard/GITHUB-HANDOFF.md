# GitHub handoff — `zero-bidboard-preview`

Private repo (David's account):

**https://github.com/DavidNiewiadomski/zero-bidboard-preview**

**Clone (HTTPS):** `https://github.com/DavidNiewiadomski/zero-bidboard-preview.git`  
**Branch:** `preview/main`

## One-time push from a machine with GitHub auth

The build VM created the empty private repo via API; `git push` from the VM failed (no credentials).

From a laptop or CI with `gh auth login` or a PAT:

```bash
cd /path/to/zero-bidboard
git checkout preview/main
git remote add origin https://github.com/DavidNiewiadomski/zero-bidboard-preview.git
git push -u origin preview/main
```

Until that push lands, David should use **`zero-bidboard-preview.tar.gz`** or zip of the repo (includes `Start-Bid-Board-Demo.command`).

## Mac agent clone one-liner (after push)

```bash
git clone https://github.com/DavidNiewiadomski/zero-bidboard-preview.git
cd zero-bidboard-preview && git checkout preview/main
bash scripts/mac-first-run.sh
```