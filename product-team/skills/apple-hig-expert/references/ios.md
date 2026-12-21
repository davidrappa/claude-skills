# HIG no iPhone: referência

## Acessibilidade

- **Contraste:** 4.5:1 pra texto normal e 3:1 pra texto grande. A HIG segue os mínimos da WCAG.
- **Alvo de toque:** 44x44 pt no mínimo.
- **VoiceOver:** rótulo com significado ("Enviar pedido", não "Botão 1"). Dica só quando a ação não é óbvia.
- **Cor:** nunca é o único sinal. Erro leva ícone ou texto junto.
- **Dynamic Type:** o layout acompanha o tamanho de fonte do sistema e não corta texto à toa.
- **Movimento e transparência:** respeite Reduzir Movimento e Reduzir Transparência.
- **Háptico:** em ação principal (sucesso, falha, troca de seleção).

Checklist:

- [ ] A tela funciona em escala de cinza?
- [ ] Todo botão tem pelo menos 44 pt?
- [ ] Todo ícone tem rótulo pro VoiceOver?
- [ ] O layout aguenta a maior fonte do Dynamic Type?
- [ ] Foi testado com Reduzir Transparência?

## Layout no iPhone

- Navegação principal embaixo (tab bar), ao alcance do polegar.
- Respeite a safe area: Dynamic Island em cima, indicador de home embaixo.
- Margem lateral comum: 16 pt. Espaçamento em múltiplos de 4 ou 8.

## Liquid Glass

Linguagem visual do iOS 26 (anunciada na WWDC25 e lançada em setembro de 2025). Material translúcido em camadas: a tab bar e os controles flutuam sobre o conteúdo.

- O material fino vai em elemento secundário (tab bar, botão flutuante).
- O texto sobre vidro precisa passar no contraste contra o fundo mais carregado.
- Não empilhe camada de vidro sobre camada de vidro.

## Cor e tipografia

- Cores semânticas do sistema se adaptam a modo claro, modo escuro e alto contraste. Num app com tema próprio, garanta as mesmas variações no tema.
- A fonte do sistema é a SF Pro. Fontes públicas da Apple: SF Pro, SF Compact, SF Mono e New York.

## Fontes

- Acessibilidade: https://developer.apple.com/design/human-interface-guidelines/accessibility
- Botões (alvo de 44x44 pt): https://developer.apple.com/design/human-interface-guidelines/buttons
- Tipografia: https://developer.apple.com/design/human-interface-guidelines/typography
- Cor: https://developer.apple.com/design/human-interface-guidelines/color
- Layout: https://developer.apple.com/design/human-interface-guidelines/layout
- Materiais: https://developer.apple.com/design/human-interface-guidelines/materials
- Designing for iOS: https://developer.apple.com/design/human-interface-guidelines/designing-for-ios
- Contraste WCAG: https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
