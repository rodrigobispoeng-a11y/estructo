## 25/12/2026 — MET.30f e MET.30g Vistas vinculadas e corte de seção no editor das peças metálicas

Pedidos do Eng. Rodrigo de 25/12/2026, 22h55 e 22h56 UTC: «Deixe a vista superior e frontal dos perfis sempre vinculadas (ajuste em um se reflete no
outro para sempre terem o mesmo comprimento», «Crie a opção de criar um corte em qualquer ponto da peça», «Corte de seção» e «A caixa de escopo da
inserção do corte define a profundidade da vista».

- MET.30f: as vistas ao longo da peça que a folha gera (a de cima, a de frente e a outra mesa) têm sempre a mesma escala, o mesmo começo e a mesma
  interrupção. Mudar a escala de uma muda a de todas; mover uma ao longo da peça leva as outras (na outra direção ela anda sozinha). Os cortes e as notas
  abrem ou fecham o espaço em volta. O corte e a vista criada no editor continuam sozinhos. `projecao_metalica.vinculadas` e `mover_com_as_vinculadas`.
- MET.30g: «Corte de seção» pede só um ponto da peça; a linha de corte sai sozinha, de um lado ao outro da vista. O segundo clique abre a caixa de
  escopo, com a profundidade escrita ao lado, e dá o lado e até onde a vista mostra; o terceiro põe o corte. O botão «Criar corte» virou «Corte por
  linha» (linha livre, com a janela), também com a profundidade pela caixa como primeira opção. `ferramentas_metalica.CorteDeSecao`.
- Corrigido: a cota acumulada feita à mão numa vista que muda de escala saía medida pela vista do lado (0, 125 e 250 em vez de 0, 50 e 100 mm).

Oráculo à mão em `tests/test_editor_metalica_met30f.py`. Revisão independente: um achado grave (a cota acima) e dois médios, corrigidos com teste.
Capturas 6 e 7 por `tools/bench/capturar_met30d.py`.

**Pendências:** um ponto clicado dentro da interrupção vale como a posição correspondente na parte escondida da peça.

Telas aprovadas pelo Eng. Rodrigo em 25/12/2026, 23h53 UTC (MET.30d a MET.30g).

26/12/2026, junção com o MET.25b: o símbolo de solda que a folha põe agora é da vista em que aponta (anda com ela ao mover e ao trocar a escala, com a
seta no mesmo ponto da peça). A moldura da vista não conta o símbolo, e o corte que não tem como chegar mais perto sem cair nele guarda o passo que
falta (`aplicacao["passos_devidos"]`), para a escala poder ir e voltar.
