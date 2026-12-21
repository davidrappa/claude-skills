---
name: apple-hig-expert
description: "Use ao desenhar ou revisar tela de app iOS (inclusive React Native) contra as Human Interface Guidelines da Apple: contraste, alvo de toque, Dynamic Type, VoiceOver, safe area e Liquid Glass. Mede contraste e alvo com hig_checker.py."
license: MIT
metadata:
  version: 1.1.0-slim.1
  author: Alireza Rezvani
  upstream: product-team/apple-hig-expert/skills/apple-hig-expert @ 40b19f35
---

# Apple HIG

Regras da HIG que valem pra app de iPhone. A HIG muda a cada iOS: quando uma regra pesar na decisão, confira a página da Apple citada em `references/ios.md`.

## Antes de começar

Se o projeto tem handoff ou design system (Figma, tokens, tema), ele manda. A HIG entra pra pegar o que o handoff não cobre e pra apontar violação mensurável, não pra trocar o estilo da marca.

## Checagens com script

`scripts/hig_checker.py` usa só a biblioteca padrão, sem rede.

```bash
python3 scripts/hig_checker.py contrast "#8E8E93" "#FFFFFF"   # passa com >= 4.5:1
python3 scripts/hig_checker.py target 32 32                   # passa com >= 44x44 pt
python3 scripts/hig_checker.py batch audit.json               # 100 menos 10 por falha
```

```json
{
  "checks": [
    {"type": "contrast", "name": "legenda-no-card", "fg": "#8E8E93", "bg": "#FFFFFF"},
    {"type": "target", "name": "botao-fechar", "w": 32, "h": 32}
  ]
}
```

O script aplica 4.5:1 a todo texto. Texto grande (18pt, ou 14pt em negrito) precisa só de 3:1: julgue esse caso na mão.

## O que revisar

1. **Contraste.** 4.5:1 pra texto normal e 3:1 pra texto grande. Em fundo translúcido (Liquid Glass, blur), meça contra a parte mais carregada do fundo e teste com Reduzir Transparência ligado.
2. **Alvo de toque.** 44x44 pt no iOS e 48x48 dp no Android. O ícone pode ser menor: aumente a área com padding ou `hitSlop`.
3. **VoiceOver.** Todo ícone sem texto precisa de `accessibilityLabel` e `accessibilityRole`. O rótulo diz o que acontece ("Comprar novamente"), não o que aparece ("ícone de sacola").
4. **Dynamic Type.** A tela tem que continuar usável na maior fonte do sistema. Texto quebra linha em vez de cortar. Limite com `maxFontSizeMultiplier` só onde o layout não comporta, e nunca desligue `allowFontScaling` em texto de leitura.
5. **Cor não é a única pista.** Status e erro levam ícone ou texto além da cor.
6. **Safe area e alcance.** Nada embaixo da Dynamic Island ou do indicador de home. Ação principal fica ao alcance do polegar, na parte de baixo.
7. **Retorno.** Ação principal tem retorno visível e, quando fizer sentido, háptico (sucesso, erro, troca de seleção).

## Como reportar

Comece pelo veredito e depois liste cada achado com o que mudar, por quê e como. Marque a confiança: 🟢 medido com o script, 🟡 precisa testar no aparelho, 🔴 suposição.

> **2 ajustes antes do release.**
> 1. Legenda `#8E8E93` no card branco dá 3.26:1. Escureça pra `#6E6E73` ou mais. 🟢
> 2. Botão de fechar tem 32x32 pt. Mantenha o ícone e aumente a área pra 44x44 com `hitSlop`. 🟢
> 3. O card translúcido sobre a foto precisa de teste com Reduzir Transparência. 🟡
