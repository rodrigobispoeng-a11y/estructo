## 25/12/2026 — MET.22: detalhe de fabricação da estrutura metálica

**O que mudou:** o edifício metálico ganhou a pasta «Estrutura metálica» e a etapa «Montagem e fabricação» no Gerar detalhamento. Saem a locação dos pilares, as
plantas de montagem, as elevações por eixo, as bases, as ligações, um desenho por conjunto (pilar, viga, treliça, terça, contraventamento), as chapas e a lista de
material com perfis, chapas, parafusos, chumbadores, peso e área de pintura. Peças iguais dividem a marca. Quinze critérios novos «Metálicas: detalhe, …».

**Código:** `estructo/aco/fabricacao.py` (as peças), `aplicacoes/metalica_folha.py`, `metalica_montagem.py` e `metalica_desenho.py` (os desenhos). Concreto armado,
protendido e pré-moldado não mudam: a categoria só existe no edifício metálico.

**Testes:** `tests/test_fabricacao_metalica_met22.py` (peso, comprimento, furos, parafusos, recortes e emenda com conta à mão; cada furo da viga coincide com o do
pilar) e `tests/test_fabricacao_metalica_tela_met22.py`. Capturas: `tools/bench/capturar_met22.py`.

**Corrigido pelo teste:** a viga apoiada em viga, sem os apoios marcados, contava o recuo do eixo da outra e não da face da alma (4,3 mm no exemplo).

**Revisão independente:** reprovou na primeira rodada, com três erros, corrigidos e com teste: a viga engastada na alma cruzava o enrijecedor da viga que chega à
mesa (agora sai chapa simples e um aviso de que ela não transmite momento); a chapa da viga U ficava fora da alma numa das pontas; e vigas de alturas diferentes dos
dois lados da alma sobrepunham furos. O teste novo confere que nenhuma peça ocupa o lugar de outra. O chumbador passou a sair com o comprimento de corte.

**Pendências:** ok visual do Eng. Rodrigo; chapas de nó (MET.22b); verificação da ligação típica (MET.22c).
