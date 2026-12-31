# Site de treinos automático

## Antes de começar
No intervals.icu, em Settings, conecte o **Garmin Connect direto** e peça o histórico antigo.
Atividades que chegam pelo Strava não são liberadas pela API e não aparecem no site.

## Instalação (uma vez só)
1. Crie uma conta no github.com e um repositório **público** chamado `training`.
2. Envie para ele o conteúdo desta pasta, mantendo `.github/workflows/sync.yml` nesse caminho.
   No Mac, a pasta `.github` fica oculta: use Cmd+Shift+. no Finder para vê-la.
3. No intervals.icu, em Settings > Developer Settings, copie sua API key.
4. No repositório: Settings > Secrets and variables > Actions > New repository secret.
   Nome: `INTERVALS_API_KEY`. Valor: a chave. Não coloque a chave em nenhum arquivo.
5. Settings > Pages > Source: **GitHub Actions**.
6. Aba Actions > Atualizar site > Run workflow. A primeira vez demora, pois lê a FC de todo o histórico.

O site fica em `https://lszeckir.github.io/training/` e se atualiza a cada 3 horas.

## Observações
- O site é público: distâncias, nomes dos treinos e FC ficam visíveis.
- Os recordes são uma lista fixa (links do Strava) dentro do `index.html`.
- O GitHub pausa agendamentos após 60 dias sem alterações no repositório; reative na aba Actions.
- Provas e zonas de FC estão no `index.html` (`PROVAS`, `ZR`, `ZBK`).
