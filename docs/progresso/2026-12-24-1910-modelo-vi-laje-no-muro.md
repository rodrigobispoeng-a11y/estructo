## 24/12/2026 — Auditoria: laje apoiada em muro no Modelo VI

**Erro corrigido**
- No Modelo VI, a laje apoiada no muro integrado ficava num apoio externo na cota dela: a carga não chegava ao muro nem à fundação dele. Com viga sobre o mesmo muro e a laje travando o topo, o pórtico nem
  resolvia (S2-ELO-DIAFRAGMA). Agora a laje liga ao nó do topo do fuste mais perto por uma barra curta articulada: passa a força, segue contínua sobre o muro e não o engasta (D-193 item 2).
- No muro não integrado, a linha da laje a menos de 0,5 m da borda de um pilar era levada ao pilar; agora a reação fica no muro e vai ao cálculo isolado dele (S.7e2).
- Modelo IV e edifício sem muro não mudam.

**Oráculos** (`tests/test_modelo_vi_laje_no_muro.py`): equilíbrio, com dois muros iguais e a laje entre eles; metade do total na base de cada muro. As reações dos muros ficaram iguais às do Modelo IV
(75,94 e 76,06 kN; antes, 41,8 kN em cada um e 34 kN perdidos no apoio externo).

**Reprocessar:** edifício em Modelo VI com laje apoiada em muro (integrado, ou não integrado com pilar encostado).
