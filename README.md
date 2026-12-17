# cros-helpers

Pontes entre o Ash e os serviços Linux reais: rede (via NetworkManager),
gerente de sessão, energia, host-bridge, conta e sistema. Traz serviços
para `dinit` e `systemd`, e roda sem gerenciador via `cros-helpers-run`.

Documentação geral: repositório `cros-docs` (`../cros-docs`).

> Aviso: o MVP congela o Chromium no pin de origem
> (https://github.com/Cam396/aurade, `158.0.8115.0`), sem fixes de segurança automáticos do upstream.
