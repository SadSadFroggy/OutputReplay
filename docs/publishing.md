# From local folder to GitHub

1. Run the offline demo and the tests locally first. Read the code and make one change you can explain, for example replacing a demo input and its expected answer with a synthetic case of your own.
2. Make a new **empty** repository on GitHub (suggested name: `outputreplay`). Review what will be public. The starter already contains a README, license, contribution guide, test workflow and a project context file.
3. Use GitHub Desktop to add this folder as a local repository and publish it, or use the commands GitHub shows for pushing an existing local repository. For the command-line route, initialize Git and preview the included files before committing:

```bash
git init -b main
git add .
git status --short
git commit -m "Add structured-output replay prototype"
```

Copy the remote and push commands from your empty GitHub repository. Do not publish private cases, test reports, or model credentials. Local report output under `runs/` and files under `private/` are ignored, but you are responsible for checking what you commit. No package has been published to a registry.

4. Open GitHub's Actions tab to verify the tests run on the public repository. Link the README in a small, appropriate pilot invitation instead of claiming compatibility or adoption.

For your first **upstream** contribution, read the project's contribution policy, check for duplicates, and offer a small, verified regression fixture or documentation improvement tied to an actual problem. Don't drop this entire project into another project's issue queue. Some projects require AI-assistance disclosure or signed-off commits.
