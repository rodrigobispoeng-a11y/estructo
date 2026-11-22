## 22/11/2026 — Processamento global: detalhamento integrado e execução em paralelo

Pedidos do Eng. Rodrigo (22/11, 18h30 Cuiabá): «acha que já daria pra integrar o detalhamento e dimensionamento ao
processamento global?» (resposta: sim, começando por fazer a grelha da Cobertura resolver); e, às 18h40, «no
processamento global, devemos garantir um processamento rápido (pilares em paralelo, etc) utilizando todos os
processadores disponíveis». Base: PR #567 (janela de andamento), sem refazer.

O que mudou:
- Grelha da Cobertura (não resolvia, sem vigas, lajes e punção): P6, P7, P10 e P11 seguem até o Reservatório com seção
  menor e a mola G7/G11 do apoio ficava sem fórmula (S2-MOLA-REGRA). Hipótese conservadora D-473: o lance de cima não
  entra (regra do topo do pilar medida no CT-D1), com aviso K3-MOLA-SECAO-VARIA. Teste com conta à mão no lugar do
  teste que esperava o bloqueio (`test_mola_g7_s2b2b4.py`).
- Passo «Detalhamento» no global (`execucao_global.DETALHAR`): o Processar do plano (`processar_global(...,
  detalhar=True)`) gera os detalhes dos grupos escolhidos pelas aplicações validadas, na ordem do Rodrigo (vigas,
  pilares, sapatas, blocos, muros, lajes, punção, escadas), com o que o global calculou: as grelhas já resolvidas (vigas,
  lajes e punção não resolvem de novo; `grelhas=` em `vigas_do_modelo`, `laje_desenho` e `puncao_desenho`), pilares,
  sapatas e blocos dimensionados e os muros pelo MuroCalc (tipo «muros» novo no Detalhar elementos). A janela
  principal aplica pelo mesmo comando do Detalhar elementos (um desfazer; editado e verificado não se sobrescrevem;
  folha emitida pede confirmação, D-391). Os Dimensionar das abas continuam só dimensionando.
- Desempenho: todos os processadores (`eg.processos_disponiveis()`; antes, no máximo 4 menos 1); o pórtico roda num
  processo próprio ao mesmo tempo que as grelhas; as flechas das vigas (Branson, D-287) rodam em paralelo; o solver
  «auto» passa à SuperLU quando a meia banda depois do RCM passa de 64 GL (ADR-0009 já previa: grelha do Tipo com
  4.572 GL, banda 2,3 s × SuperLU 0,034 s, mesma solução a 3e-11); a iteração de Branson não calcula mais o hash da
  grelha inteira a cada passo; montagem do elemento sem `np.kron`/`np.cross` genéricos.

Edifício-modelo (`tools.exemplo_3d`, 4 processadores na nuvem, Processar «Esforços e armaduras» com detalhamento):
- antes: Cobertura sem grelha; flecha de uma viga 64 s; o global parava nas flechas por dezenas de minutos;
- agora: pórtico e grelhas 120 s (juntos), pilares 697 s (100 lances), sapatas 26 s, blocos 0,4 s, detalhamento 15 s;
  total ~14 min; 72 detalhes: 27 vigas (Cobertura inclusive), 12 pilares + 12 lances, 8 plantas de lajes, 6 sapatas,
  3 blocos, 1 estaca, 1 alavanca, 1 muro, 1 escada. Com mais núcleos (Predator), os pilares caem na proporção.
- pendências do modelo que não são do global: Tipo L3 (nervurada, L.10) e L6 (furo, L.7c) sem detalhe; VA1 com bw
  25 < 45 cm sai com a armação de partida (aviso).

Testes: `tests/test_global_detalhamento.py` (8; oráculo: o Detalhar elementos e os processamentos sozinhos, e flechas e
pilares em série × em paralelo), `test_solver_nucleo.py::test_auto_usa_a_superlu_quando_a_banda_e_larga`; vizinhos
(detalhar, ELS da grelha, solver, central de vigas, andamento, punção) passando. Suíte completa não rodada (PR em
rascunho até o ok do Rodrigo).

Pendências:
- pilares são agora 80 % do tempo: a integração da seção (Python, `concreto/secao/integracao.py`) roda milhares de
  vezes por lance na busca do menor arranjo; próximo passo de desempenho é acelerar essa integração sem mudar o
  resultado (os oráculos do U.10 conferem);
- D-473 aguarda o Rodrigo (fica a hipótese conservadora ou a soma Σ(Iᵢ/Lᵢ) com a seção de cada lance).
