---
name: design-qa
description: "Use antes de dar uma tela ou componente como pronto, ou quando a UI gerada parece genérica ou inacabada. Acha botão que não faz nada, texto placeholder, cor solta fora do tema e estado faltando (loading, vazio, erro, enviando, falha). Não bloqueia por gosto."
argument-hint: "[pasta da UI | matriz de estados CSV]"
license: MIT
metadata:
  version: 1.0.0-slim.1
  author: Alireza Rezvani
  upstream: product-team/skills/design-qa @ 40b19f35
---

# Design QA

Tela é revisada no estado bonito, populado e sem erro. Ela vai pro ar com um `onPress={() => {}}`, um "Lorem ipsum" no estado vazio e sem tela de erro. Os dois scripts pegam isso antes do usuário. Ambos usam só a biblioteca padrão e não acessam a rede.

## Fluxo

```bash
# 1. Código: tem algo inacabado?
python3 scripts/finish_lint.py src/screens/Compras --output json
# 2. Estados: cada superfície tem loading, vazio, erro, enviando, falha?
python3 scripts/state_matrix_checker.py --matrix estados.csv --evidence-root .
```

**Passo 1.** Lê `.tsx`, `.ts`, `.jsx` e `.js`.

Bloqueia:
- handler vazio ou que só loga (`onPress={() => {}}`, `undefined`, `console.log`);
- handler marcado com TODO;
- texto placeholder (lorem ipsum, TODO, TBD, `[Insert ...]`, "coming soon", XX).

Avisa:
- dado de exemplo (John Doe, example.com);
- mais de 12 cores hex soltas fora dos arquivos de tema (`--max-raw-colors`);
- traços de template (gradiente roxo, ALL CAPS espaçado, "→" no fim do botão, frases-clichê).

Ignore os achados de web (`DEAD_LINK`, `FOCUS_REMOVED`, `BUTTON_NO_ACTION`), que não se aplicam a React Native. Pra suprimir uma linha intencional, comente `design-qa: allow CODIGO (motivo)`.

**Passo 2.** Cada superfície tem um tipo, e o tipo define os estados obrigatórios. Estado fora da lista conta como faltando. DONE precisa de evidência (print, nome de teste ou story). NA precisa de motivo.

| Tipo | Estados (bloqueantes em negrito) |
|---|---|
| `data_view` | **loading**, **empty**, **error**, populated, long_content |
| `form` | default, **focus_visible**, **validation_error**, **submitting**, success, **server_error** |
| `action` | default, hover, **focus_visible**, disabled, **busy**, **failure** |
| `control` | default, hover, **focus_visible**, active, disabled |
| `media` | loading, **error**, populated |
| `page` | **narrow_320**, wide_1440, long_content |

No app nativo:
- marque `hover`, `focus_visible` e `wide_1440` como NA com motivo ("app nativo, sem mouse nem teclado");
- use `narrow_320` pro menor aparelho suportado (iPhone SE) e `long_content` pro nome de produto mais longo real;
- adicione estados do produto com `--require` (ex.: `--require data_view:offline`).

Modelo em `assets/states.example.csv`. O que é "pronto" em cada estado está em `references/states.md`.

## Regras

- **Fora da lista é faltando.** Estado que ninguém escreveu não foi construído.
- **Não bloqueie por gosto.** Traço de template só avisa. Se o handoff pede aquele visual, está certo.
- **NA e supressão precisam de motivo** que um revisor consiga checar.
- **Não é laudo de acessibilidade.** Contraste, alvo de toque e VoiceOver ficam com a `apple-hig-expert` e com teste no aparelho.
