## 14/12/2026 — AT.1: Articular um trecho de viga, como no Modelador do TQS (D-2290..2293)

- Mudou: `Viga.articulacoes` (s do apoio, lado do trecho e os fatores de flexão, flexão lateral, torção e translação,
  0 articulado a 1 engastado); comando de domínio `articulacao_trecho.articular_trecho` (clique de novo retira) e
  `ponta_do_trecho` (apoio mais perto e lado: gancho do brilho perto do apoio, combinado com a thread da troca de
  pavimento); pórtico e grelha levam a vinculação à ponta da barra do trecho (`BarraAnalitica.articulacao_i/j`), o
  solver condensa a liberação (fator 0) ou a mola em série (Monforton e Wu, `Elemento.molas_ponta`); critério
  `articulacao_trecho_viga`; espelhar a viga leva a articulação ao mesmo apoio; Vigas › Ligações › «Articular um
  trecho» com a janela «Vinculação de trecho de viga» e o símbolo com o fator na planta, fora da face do pilar.
- Testes: `tests/test_articulacao_trecho_at1.py` (23; oráculos à mão de molas em série, liberação, comando, pórtico,
  grelha, tela). Grelha, pórtico e solver (123 arquivos) passando.
- Capturas: `docs/capturas/AT.1-janela-vinculacao.png`, `AT.1-planta-simbolo.png`, `AT.1-planta-botao.png`.
- Ok visual do Eng. Rodrigo em 14/12/2026 03h44 UTC («Aprovar como está»). Pendente: rodada AT.2 no TQS (palavras do LDF, translação, vão da mola); AT.3 editar a
  articulação existente e Dividir/Unir.
