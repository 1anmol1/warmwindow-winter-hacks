# Publish with real history

Use the supplied `warmwindow.git.bundle` to preserve the four actual development commits. Download it and open a terminal in the download directory:

```sh
git clone warmwindow.git.bundle warmwindow
git -C warmwindow log --oneline
```

Review, run and make your own genuine improvements. At https://github.com/new create a **public** empty repository named `warmwindow-winter-hacks` (do not initialize it with README, license or gitignore). Then from the cloned project:

```sh
cd warmwindow
git remote set-url origin https://github.com/1anmol1/warmwindow-winter-hacks.git
git push -u origin main
```

Authenticate using GitHub's normal credential helper or CLI. Never paste tokens into chat. Confirm your actual repository link opens signed out, review AI disclosure, and record the demo yourself. If you use a different account/name, adjust the URL. The URL is suggested, not an existing repository.
