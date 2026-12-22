## 11/12/2026 — VI.10b10 Canto de balanços da OBRA-8 (carga do LDF em pilar que muda de seção)

- Item: VI.10b10 (thread «Corrigir o canto de balanços da OBRA-8»). Faixa de dúvidas D-1750..1759 (usada D-1750).
- Sintoma: OBRA-8, 04-TIPO_02, canto de balanços sobre P955–P960. V303 TSd 87,8 kN·m (TQS 0,007 tf·m), V305 M+
  437 kN·m (TQS 1,3 tf·m), V327 TSd 50,6, V330 M 196 kN·m. A grelha da planta sozinha já dava isso.
- Causa: o LDF tem «Cargas em pilares» (`P945/P947/P949 20.00`, casos 1 e 3). A importação põe a carga no nó do pilar
  da planta, centro da seção que chega (25 × 50). O lance que sobe é 25 × 19 com inserção pelo canto 3, e o Estructo
  só olhava a seção que sobe: o ponto ficava fora do pilar e a carga de 196,1 kN ia à ponta de barra mais próxima com o
  transporte r × F (K4-PONTUAL-FORA). A do P949 caiu no canto V303/V330 a 3,41 m (669,7 kN·m), a do P947 no nó 51
  (68,6 kN·m). Não era a geometria do canto nem os nós 332–345 (cargas excêntricas pequenas de paredes em V312–V336).
- O que mudou: `estructo/analitico/cargas.py` (`_secoes_dos_pilares`: as seções que sobe e que chega; `_quem_recebe` e
  `_pontuais_na_grelha` aceitam qualquer das duas). Teste `tests/test_pontual_secao_que_chega_bal1.py` (oráculo à mão,
  falha sem a correção). Dúvida D-1750.
- Resultado (global na nuvem, 4 processos, main 7c1c185 + correção), ELU1 em kN e kN·m:
  V303 T 87,8 → 0,0, M −128 → −0,2, V 207 → 2,8; V305 M+ 433 → 0,6, V 442 → 27,2; V327 M+ 259 → 0,7, T 50,6 → 0,1;
  V330 M+ 196 → 0,0, V 279 → 3,4. Comparação da planta com o VGESFS do TQS: 140 → 198 linhas dentro, 354 → 322 fora;
  V303 e V305 dentro (V305 Mk− 11,6 × 13,1; Vk 19,3 × 17,9).
- Pendências (fila): V306, V327 e V330 ainda fora no Mk+ e no cortante (TQS Mk+ 17 kN·m na V327 e R mín −23,6 kN no
  P957): a envoltória do TQS é do pórtico com vento (TEV com VENT1–4 e casos _V); o Estructo dá quase só a vertical
  nessa torre de escada. Carga das escadas L8007/L8008 do TIPO_02 não importada («não está na geometria»).
