## 05/12/2026 — G.17a–c cotagem automática das plantas de fôrmas

- `estructo/desenho/cotagem_automatica.py` (sem Qt): `cotas_da_planta` (faces dos pilares vistos da linha de cota, eixos
  de locação ou alinhamentos dos centros, acumulada, total, aberturas e furos de laje), `cotar` (comando «Cotar
  automaticamente», um Ctrl+Z) e `completar_diferenca` (trava a cota automática editada à mão e lembra a apagada, na
  mesma diferença do comando do usuário, dentro do `Historico.executar`).
- Âncoras novas em `cotas.mapa_de_ancoras`: centro do pilar (`|n<N>c`), vértices das aberturas (`|n<N>a<k>`) e dos furos
  das lajes (`|n<N>h<j>v<k>`).
- Modelo: `DesenhoPlanta.cota_auto`/`cota_travada`; `CotagemPlanta` (registro por planta, `Edificio.cotagens`), fora da
  assinatura do cálculo; `GrupoTitulosPlanta` e `CotagemPlanta` contam como anotação (`so_anotacao`).
- Critérios (Formas): o que cotar, afastamento 12 mm, passo 7 mm. Botão «Cotar automaticamente» no grupo Cotas (esta
  planta ou todas), dica e ícone; comando MCP `cotar_automaticamente`.
- Pedido das 17h09 (Cuiabá): cota paramétrica que não acompanhou a seção do pilar (modelador, cadeado fechado, painel
  Propriedades, Edifício-exemplo 3D). Não reproduzido no código atual, nem com o arquivo do exemplo e clique real;
  `tests/test_cota_parametrica_painel.py` fixa os casos. A pasta local do Eng. Rodrigo está numa versão antiga.
- Dúvida D-1123 (hipótese). Capturas `docs/capturas/G.17-*.png`.
- Revisão independente (REPROVADO, corrigido): cópia de cota automática virava a chave da regeneração (agora vira cota
  comum); face ao eixo do pilar excêntrico; cota movida junto com o pilar trava; testes de desfazer, cópia e pilar
  apagado pelo histórico; referência a prancha de projeto real tirada do código.
- 17h41 (Cuiabá) «cote as vigas internas também»: G.17d, cadeia de través em cada trecho interno (vão livre e largura,
  D-1124); âncoras novas nos lados das faixas das vigas (meio e 1/4, 1/3, 2/3, 3/4).
- 17h46 e 17h47: furos cotados em relação às vigas (cadeia viga–furo–viga) e face a face dos pilares ao lado das vigas
  internas; a cadeia de través foge de furos, títulos e vigas paralelas (D-1124).
- Pendente: ok visual do Eng. Rodrigo; G.17e (lado a lado com planta de fôrmas do escritório).
