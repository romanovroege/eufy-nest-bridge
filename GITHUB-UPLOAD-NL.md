# GitHub publiceren en EXE bouwen

1. Pak de ZIP uit. Open de map `eufy-nest-bridge`.
2. Maak op https://github.com/new een lege repository `eufy-nest-bridge` aan (geen README of licentie toevoegen). Kies eerst Private voor controle.
3. Installeer Git for Windows indien nodig. Open Git Bash in de uitgepakte map en voer uit:

```bash
git init -b main
git add .
git status --short
git commit -m "Initial release v0.27.6 - installer preview"
git remote add origin https://github.com/romanovroege/eufy-nest-bridge.git
git push -u origin main
```

Controleer de lijst vóór commit op privébestanden. Git neemt ook de verborgen `.github` en `.gitignore` mee. Als de repository al bestanden bevat, clone die eerst en kopieer de projectbestanden daarin; force-push niet.

4. Ga op GitHub naar Actions > Build Windows installer > Run workflow > main. Wacht tot de build groen is. Download het artifact EufyNestBridge-Setup-x64, pak het uit en test de EXE. Bij fouten open je de buildlog. Deze workflow is nog niet uitgevoerd.
5. Ga naar Releases > Draft a new release, maak tag v0.27.6, voeg EXE en SHA256.txt toe en publiceer na succesvolle Windows-test. Verander de repository pas naar Public na controle. MIT is de licentie voor eigen code; zie THIRD_PARTY_NOTICES.md.

De installer is niet digitaal ondertekend. Windows kan waarschuwen. De achtergrondservice is nog niet gebouwd; autostart werkt bij aanmelden, niet bij uitloggen.
