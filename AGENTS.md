# Repository instructions

- Follow RenderViewPRO_Project_Agenda.md and work within the milestone the user authorizes.
- Verify Blender API behavior on the installed build before treating features as supported.
- Keep native render shortcuts intact while default-viewer substitution is unverified.
- Use disposable factory-startup scenes for integration tests and record the tested engine and Blender build.
- Build local test archives with Blender's extension CLI. Keep generated archives and logs under dist/.
- Keep only the user-approved ZIP in the stable directory. The approved version is 0.0.21. Leave the stable directory untouched unless the user explicitly authorizes a replacement.
- Launch Blender builds and test processes from dist/ using absolute source and test paths. Blender on Windows can leave stray thumbnail directories in its working directory.
