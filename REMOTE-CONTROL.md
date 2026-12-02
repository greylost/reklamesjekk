# Claude remote-control for /srv/reklamesjekk

`claude remote-control` kjører i en tmux-økt som en systemd-brukertjeneste.
Den starter av seg selv når serveren starter, og overlever at du logger ut.

Åpne økten fra Claude-appen på mobil eller fra claude.ai/code. Den heter **reklamesjekk**.

## Filer og innstillinger

- Tjenestefil: `~/.config/systemd/user/reklamesjekk.service`
- Autostart: slått på (`systemctl --user enable reklamesjekk`)
- Linger: på (`loginctl enable-linger`), så tjenesten kjører også når du ikke er logget inn
- Tmux-socket: egen socket som heter `reklamesjekk` (`tmux -L reklamesjekk`), atskilt fra de vanlige tmux-øktene dine

## Vanlige kommandoer

| Hva | Kommando |
|---|---|
| Se status | `systemctl --user status reklamesjekk` |
| Start | `systemctl --user start reklamesjekk` |
| Stopp | `systemctl --user stop reklamesjekk` |
| Start på nytt | `systemctl --user restart reklamesjekk` |
| Slå av autostart | `systemctl --user disable reklamesjekk` |
| Slå på autostart | `systemctl --user enable reklamesjekk` |
| Se økten i terminalen | `tmux -L reklamesjekk attach -t reklamesjekk` |
| Gå ut av økten uten å stoppe den | `Ctrl-b`, slipp, så `d` |
| Se logg | `journalctl --user -u reklamesjekk` |

## Pass på

- **Ctrl-c stopper den ikke for godt.** Tjenesten starter Claude på nytt etter 10 sekunder.
  Bruk `systemctl --user stop reklamesjekk` når du vil stoppe den.
- **Kjør aldri to samtidig.** Har du en gammel tmux-økt som heter `reklamesjekk` på standard-socketen,
  må du fjerne den før du starter tjenesten:
  ```bash
  tmux kill-session -t reklamesjekk
  systemctl --user start reklamesjekk
  ```
- **Etter endringer i tjenestefilen**, kjør:
  ```bash
  systemctl --user daemon-reload
  systemctl --user restart reklamesjekk
  ```
- Bruker du `systemctl --user` fra et skall uten innlogging, og får feilmeldingen "Failed to connect to bus",
  kjører du først:
  `export XDG_RUNTIME_DIR=/run/user/$(id -u)`

## Tjenestefilen

```ini
[Unit]
Description=Claude remote-control i tmux (/srv/reklamesjekk)

[Service]
Type=forking
WorkingDirectory=/srv/reklamesjekk
Environment=PATH=/home/claude/.local/bin:/usr/local/bin:/usr/bin:/bin
# Egen tmux-socket (-L) så tjenesten ikke blandes med dine vanlige tmux-økter
ExecStart=/usr/bin/tmux -L reklamesjekk new-session -d -s reklamesjekk -c /srv/reklamesjekk -x 200 -y 50 /home/claude/.local/bin/claude remote-control --name reklamesjekk
ExecStop=/usr/bin/tmux -L reklamesjekk kill-session -t reklamesjekk
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```

## Første gang du bytter fra den gamle tmux-økten

```bash
tmux kill-session -t reklamesjekk
systemctl --user start reklamesjekk
systemctl --user status reklamesjekk
```
