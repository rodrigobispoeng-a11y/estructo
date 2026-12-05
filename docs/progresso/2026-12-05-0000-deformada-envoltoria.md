## 05/12/2026 — Deformada do pórtico na envoltória sem barras tortas

Pedido do Eng. Rodrigo (05/12/2026 00h10 Cuiabá, captura do edifício-exemplo): barras com formato estranho na deformada
do pórtico espacial (degraus, zigue-zagues, pilares tortos).

- Causa: na «Envoltória ELU: máximos» (a opção que abre a janela) cada estação tomava a translação da combinação de
  maior |u| ali. Estações vizinhas da mesma barra, e barras vizinhas, vinham de combinações diferentes, com direções
  diferentes: a linha desenhada juntava formas de várias combinações. Numa combinação só a deformada já era contínua
  (conferido nos 265 trechos do edifício-exemplo: nenhum salto entre estações nem entre barras no mesmo nó).
- Não veio do #904 nem do #906: a escolha por estação é anterior (o #906 só guardou as translações em dicionário).
- Correção (`visualizador_esforcos.cena`): na envoltória de deslocamentos, os valores e as cores continuam os da
  envoltória, estação a estação (nenhum número muda); a FORMA desenhada é a deformada de uma combinação só, a que
  governa a cena (maior |u| nos máximos, menor pico nos mínimos). `PontoDiagrama.deslocado` guarda essa translação;
  `Cena3D.deformada_de` o nome, que a legenda mostra em segunda linha («Forma: ELU11»). Hipótese de apresentação do
  Estructo (D-695), o docs.tqs não diz como o TQS desenha a envoltória de deslocamentos.
- Teste com oráculo: `test_envoltoria_de_deslocamentos_desenha_a_forma_de_uma_combinacao_so` (pilar em balanço com
  carga em X no 1.º metro e em Y na barra toda: a combinação de maior |u| troca ao longo do pilar; oráculo = a
  deformada de cada combinação pedida sozinha). Falha na main, passa aqui.
- Capturas: `docs/capturas/deformada-envoltoria-05-12-antes.png` e `-depois.png` (mesma vista, edifício-exemplo).
- Pendência: as vigas do reservatório aparecem em «V» com 4 divisões; é a flecha real ampliada (a deformada usa as
  estações); mais divisões arredondam.
