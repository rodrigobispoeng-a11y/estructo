## 25/12/2026 — MET.22c: a prancha metálica diz quais ligações já foram dimensionadas

- O quadro de nós ganha a coluna «Ligação verificada» e aparece também o das bases; o título do detalhe diz «Resistência verificada: LG1»; a nota da lista e o aviso da geração
  separam as verificadas das que falta conferir. Sem ligações dimensionadas no projeto, a prancha não muda (D-3160).
- Defeitos que apareceram no caminho, corrigidos com teste:
  - com uma base importada para o 3D, «Gerar detalhamento» falhava: o comprimento do chumbador, em mm, era lido em polegadas. Agora a base sai com os chumbadores, as porcas,
    as arruelas, a placa do fundo, o grout e o bloco nas medidas do 3D;
  - a solda da base importada sai com a perna da conta, e não com a mínima, e a bandeira de obra só na solda de obra;
  - os parafusos da ligação típica sumiam do desenho, e o nó do quadro, quando a outra ponta da viga tinha ligação importada;
  - a cota do embutimento do chumbador reto somava meio diâmetro; o nível zero saía «-0,00».
- Da revisão independente, com um teste por caso: chapa, parafuso ou solda trocados no 3D depois de importar derrubam a verificação, também em «Ligações do projeto»; bases com
  chumbador de outro tipo ou aço são detalhes separados, com o tipo, os aços e o bloco da conta escritos embaixo do título; o gancho em J do 3D e da prancha passa a ter a
  dobra da conta (NBR 6118, 9.4.2.3); a viga soldada que chega ao mesmo nó também tem de estar verificada; as ligações sem detalhe na prancha entram na lista do que falta.
- Novo aviso (D-3265, aberta): na cobertura, a chapa de topo estendida passa do topo do pilar e deixa parafusos soltos; o detalhe não conta como verificado.
- Capturas: `docs/capturas/met22c-*.png`; script `tools/bench/capturar_met22c.py`.
