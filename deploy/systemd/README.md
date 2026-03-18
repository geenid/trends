# systemd Template

Before installing [`mitm.service`](/home/dennis/repos/man-in-the-middle/deploy/systemd/mitm.service), replace:

- `CHANGE_ME_USER`
- `CHANGE_ME_APP_DIR`

Example:

- `CHANGE_ME_USER` -> `codeandcranks.com_685axeiccss`
- `CHANGE_ME_APP_DIR` -> `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com`

Then install it:

```bash
sudo cp deploy/systemd/mitm.service /etc/systemd/system/mitm.service
sudo systemctl daemon-reload
sudo systemctl enable --now mitm.service
```
