# Casos de validação dos blocos em grade: tirantes ortogonais e escoras (D-480)

Pedido do Eng. Rodrigo (22/11/2026): «sobre as escoras, vamos montar testes para validação (entra na fase final de
validação do software)». Os arquivos desta pasta saem de `python tools/validacao_blocos_grade.py` e ficam para a fase
final de validação: refazer os mesmos blocos em outro programa de bielas e tirantes (CAST, AStrutTie, TQS) e num
modelo de elementos finitos (sólido elástico e, se possível, não linear com fissuração) e comparar.

- `casos.json`: entrada de cada caso em kN e m (contorno, altura, fck, estacas, pilar, esforços, cortes).
- `resultados.json`: a treliça do Estructo (nós com coordenadas, todas as barras com tipo e força: biela, tirante,
  escora, nodal), o resíduo do equilíbrio, a maior compressão nas escoras e, em cada corte, a soma das componentes dos
  tirantes e das escoras que o atravessam e a tração e o momento do modelo sólido elástico (R5, D-438) no mesmo plano.
- `resultados.csv`: o resumo (força de cada tirante e escora entre estacas; cortes).

| Caso | Bloco | Esforços | O que verifica |
|---|---|---|---|
| VG-01 | 2 × 3 | N | escoras sem força só com N |
| VG-02 | 2 × 3 | N, Mx | o caso que era mecanismo sem as escoras |
| VG-03 | 2 × 3 | N, Vy | cortante transversal às linhas de 3 estacas |
| VG-04 | 3 × 3 | N | simetria, estaca do centro sob o pilar |
| VG-05 | 3 × 3 | N, Vx, Vy, T | cortante nas duas direções e torção |
| VG-06 | 3 × 4 | N, My, pilar 80 × 40 | momento na direção maior |

Leitura atual (22/11/2026):
- Equilíbrio exato em todos (resíduo < 10⁻¹⁰ kN).
- Escoras: zero com N, Vx, Vy e T nos casos 3 × 3 e 3 × 4; até 44 kN de compressão no 2 × 3 com Mx (VG-02) e 27 kN com
  Vy (VG-03), menos de 3 % da força dos tirantes vizinhos.
- Tração no corte: a soma dos tirantes da treliça fica entre 1,2 e 2,2 vezes a tração do sólido elástico não
  fissurado (6,6 vezes no corte x = 1,5 do VG-06, perto da estaca da ponta, onde o sólido leva parte do esforço
  pela compressão inclinada). É a margem esperada do modelo de bielas e tirantes sobre o elástico; a comparação com
  um modelo fissurado (não linear) é o que falta para fechar a validação.

O que comparar na fase final:
1. As forças nos tirantes entre estacas (CAST ou outro programa de bielas e tirantes com a mesma topologia: tirantes
   nas linhas de estacas e escoras nas diagonais dos painéis, bielas do pilar a cada estaca).
2. A força nas escoras e a tensão nelas: largura a definir (hipótese: a da estaca), comparar com fcd2 (22.3.2) para
   ver se pode ficar sem verificação.
3. A tração e a abertura de fissuras na face de baixo entre estacas num modelo não linear, para confirmar que
   não é preciso armadura diagonal.
