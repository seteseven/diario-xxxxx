# Diário Agregado

Todo dia, um agendador gratuito do GitHub lê ~90 feeds de jornais, agrupa as matérias que falam do mesmo fato,
ranqueia (quantos veículos cobriram, recência, destaque, seus temas), resume com trechos das próprias fontes
e publica um jornal em página web (e, se quiser, manda por e-mail). Seu PC e seu celular não precisam estar ligados.

## Publicar (uma vez só, ~15 min, mais fácil pelo computador)

1. **Conta e repositório.** Entre em github.com, crie um repositório **público** (ex.: `diario-xxxxx`, com letras
   aleatórias no fim) e envie todos os arquivos desta pasta (botão *Add file → Upload files*; inclua as pastas
   `.github`, `agregador`, `docs`, `dados`, `tests`). Se a pasta `.github` não subir pelo navegador, use o
   GitHub Desktop ou me peça o passo a passo.
2. **Permissão de escrita.** *Settings → Actions → General → Workflow permissions → Read and write permissions → Save*.
3. **Ligar o site.** *Settings → Pages → Source: Deploy from a branch → Branch: `main`, pasta `/docs` → Save*.
   O endereço aparece ali mesmo: `https://SEU-USUARIO.github.io/NOME-DO-REPO/`.
4. **Primeira edição.** Aba *Actions → Edição diária → Run workflow*. Em ~2 minutos a página existe.
5. **Celular.** Abra o endereço e use *Adicionar à tela inicial* (Chrome: menu ⋮; Safari: compartilhar).
6. **Veja quais feeds funcionaram:** abra `docs/feeds.md` no repositório. Feed que falhar aparece como ❌ e a edição
   segue sem ele. Para trocar ou apagar, edite `config.yaml` (dá para editar pelo navegador do celular).

A partir daí roda sozinho todo dia, por volta das 5h (o GitHub pode atrasar de 10 a 30 min).

## E-mail (opcional, também uma vez só)

1. Na conta Google: ative a verificação em duas etapas e crie uma **senha de app** (myaccount.google.com/apppasswords).
2. No repositório: *Settings → Secrets and variables → Actions → New repository secret*, três vezes:
   - `SMTP_USER` = seu endereço do Gmail
   - `SMTP_PASSWORD` = a senha de app (16 letras)
   - `EMAIL_TO` = para onde enviar (pode ser o mesmo; vários separados por vírgula)
3. Pronto: sem esses segredos o programa simplesmente não envia e-mail. Para outro provedor, defina também
   `SMTP_HOST` e `SMTP_PORT`.

## Relatório por período

*Actions → Relatório por período → Run workflow* (funciona no app do GitHub). Preencha o que quiser:
datas (ou “últimos N dias”), termos (ex.: `cop30, desmatamento`), uma seção, e se quer receber por e-mail.
O relatório mostra as histórias que mais se repetiram, termos e expressões frequentes, o que está em alta ou
perdendo espaço, a evolução diária de cada termo e a cobertura por seção e veículo. Aparece na página inicial.
O arquivo só tem matérias a partir do dia em que o programa começou a rodar.

No computador: `python -m agregador periodo --dias 30 --termos "clima, cop30" --secao ambiente`.

## Personalizar (`config.yaml`)

- **Temas e palavras-chave:** `secoes` (`palavras` filtram; `prioritarias` dão bônus no ranking).
- **Fontes:** `fontes`. Cada linha é um feed. Para o G1 de cada estado já há uma linha.
- **Tamanho do jornal e ranking:** `jornal` e `ranking`.
- **Traduzir manchetes en/es para português:** `traduzir_manchetes: true` (usa um tradutor gratuito não oficial; se falhar, mantém o original).
- **Edição das 18h:** em `.github/workflows/diario.yml`, tire o `#` da segunda linha `cron`.

## Rodar no computador

```
pip install -r requirements.txt
python -m agregador demo      # jornal de teste, sem internet
python -m agregador feeds     # testa todos os feeds
python -m agregador diario    # gera a edição de hoje em docs/
python tests/test_basico.py
```

## Limites que vale conhecer

- **A página é pública.** O GitHub Pages gratuito não tem acesso privado. Ninguém a encontra sem o endereço
  (há `noindex` e o nome do repositório é aleatório), mas quem tiver o link abre. O conteúdo são só links e trechos de
  notícias públicas. Se quiser privado de verdade, dá para migrar depois para Cloudflare Pages com Access.
- **Resumo extrativo.** São frases das próprias fontes, não texto novo. Quando o feed só dá a manchete, o card
  fica sem resumo.
- **Idiomas.** “O que mais apareceu” é calculado dentro de cada idioma. O mesmo fato pode aparecer duas vezes,
  em português e em inglês.
- **Paywall.** Folha e NYT dão só manchete e trecho curto pelo feed.
- **Feeds mudam.** Os endereços foram escritos de memória e não puderam ser testados no ambiente de criação
  (sem internet para sites de notícia). Os marcados com `# verificar` no `config.yaml` são os menos certos.
  Espere ajustar alguns na primeira semana, olhando `docs/feeds.md`.
