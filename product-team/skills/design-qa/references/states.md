# Estados: o que cada um precisa pra estar pronto

Um estado está pronto quando foi desenhado, construído e tem evidência: print, story ou teste que o renderiza. "Depois a gente trata" é MISSING.

- **Loading.** Mostre o layout que vai aparecer, com skeleton do tamanho do conteúdo, quando a espera passar de cerca de 1 s. Abaixo de 0,1 s, não mostre nada. Acima de 10 s, mostre progresso e deixe a pessoa fazer outra coisa. São os limites de tempo de resposta de Nielsen.
- **Vazio.** Diga por que está vazio e qual o próximo passo ("Você ainda não fez compras. Ver lojas"). Primeiro uso, filtro sem resultado e lista limpa pela pessoa pedem textos diferentes.
- **Erro.** Diga o que aconteceu e o que fazer, sem pedir desculpa e sem ser vago. Preserve o que a pessoa digitou. Erro de campo fica junto do campo.
- **Desabilitado.** Botão desabilitado precisa de um motivo visível perto dele. Se não tiver, não deveria estar desabilitado.
- **Enviando / ocupado.** Desabilite o gatilho e mostre o progresso no lugar ("Enviando…"), sem mudar a largura do botão.
- **Falha.** Ação assíncrona falha. Diga que falhou e ofereça tentar de novo.
- **Conteúdo longo.** Teste com o maior valor real (nome de produto em 3 linhas, loja com nome comprido, lista com 200 pedidos). Quebre linha por padrão. Só corte com reticências se houver um jeito de ler o valor inteiro.

## Evidência

| Evidência | Serve pra |
|---|---|
| Caminho de print (`shots/compras-vazio.png`) | Qualquer estado. Use `--evidence-root` pra checar se o arquivo existe. |
| Nome de teste (`test:mostra estado vazio`) | Comportamento (enviando, falha). Prova que funciona, não que está bonito. |
| Story (`story:OrderCard/Erro`) | Estados de componente. |

## Fontes

- Nielsen, 10 heurísticas de usabilidade (1: visibilidade do status do sistema; 9: recuperação de erro): https://www.nngroup.com/articles/ten-usability-heuristics/
- Nielsen, limites de tempo de resposta: https://www.nngroup.com/articles/response-times-3-important-limits/
- NN/g, estados vazios: https://www.nngroup.com/articles/empty-state-interface-design/
- Material 3, estados de interação: https://m3.material.io/foundations/interaction/states/overview
