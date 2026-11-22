## 22/11/2026 — Editor de armaduras: duplo clique no ferro abre a forma real

Pedido do Eng. Rodrigo (thread «Editor de armadura», 19h39 Cuiabá): duplo clique na armadura abre uma janela com o
desenho real do ferro, as medidas dele e das dobras, a bitola numa lista e o comprimento das dobras editável.

O que mudou:
- `estructo/desenho/forma_ferro.py` (novo, sem Qt): medidas externas por trecho (eixo + ø/2·tg(θ/2) por ponta
  dobrada), trecho esticado na própria direção (a perna cresce pela ponta solta), troca de bitola mantendo as medidas
  externas (barra aberta: trechos; estribo: cantos pela bissetriz), gancho no eixo refeito pela norma (9.4.2.3 e
  9.4.6.1) e C declarado da aplicação acompanhando a mudança.
- `comandos_documento.editar_forma_ferro`: um comando, um desfazer.
- `VistaDocumento.ferroDuploClique` e `EdicaoDocumento.editar_forma_ferro`: vale em todo detalhe aberto no editor
  comum (pilares, blocos, vigas, lajes e o detalhe à mão).
- `estructo_ui/janelas/forma_ferro.py`: desenho em escala com as dobras no raio real, cotas verdes, ângulos, título
  com N, ø e C; aço, bitola, posição, quantidade ou espaçamento e um campo por trecho (gancho e estribo só leitura).
- Teste novo `tests/test_forma_ferro.py` (oráculos à mão no cabeçalho). Testes do editor: passaram.
- Captura `docs/capturas/ARM-editar-ferro-duplo-clique.png`.

Pendências: sapata e alavanca no editor comum (sem o quadro fixo); Juntar ferros e Nota; grupo do elemento
(pilar: verificar seção, lâminas, superfícies); conferência adotada × calculada no painel lateral.

Grips alinhados (pedido das 19h45 Cuiabá): `ferro_desenho.mover_grip_alinhado`, ligado no editor por
`VistaDocumento.grips_alinhados` e `mover_vertice(..., alinhado=True)`: barra reta estica no alinhamento; ponta de
perna estica a perna (no U, as duas); canto alonga o U levando a perna; gancho anda inteiro. Estribo fechado como
antes. Testes em `tests/test_forma_ferro.py`. Pendência: as medidas do croqui escritas pelo gerador (ex.: «54») são
textos soltos e não acompanham o ferro; passam a sair do próprio ferro.
