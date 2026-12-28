## 26/12/2026 — AS.4m: perfil de aço curvo no Tekla

- Envio: a barra curva vai como peça curva nativa do Tekla, e o aviso «não foram ao Tekla (perfil curvo)» sai. O reenvio procura a mesma peça.
- A ponte acha o giro da seção comparando a caixa e o centro de gravidade da peça feita com os calculados aqui (D-3732).
- Volta: importar e «Atualizar pelo Tekla» trazem pontas, raio, lado, giro e perfil da barra curva, também da reta que se curvou lá.
- A peça de vários pontos feita no Tekla não derruba mais a leitura quando entra no registro das peças.
- Testes: `tests/test_tekla_curvo_as4m.py`. A caixa, o centro e o volume conferem com os da malha do 3D, outra conta, e com a mão nos tubos.
- A ponte em C# compila contra as bibliotecas do Tekla 2025. No programa, ver a rodada abaixo.
- Revisão independente: achou o arco virado na barra girada a 45°, o giro trocado na peça cortada no Tekla e a barra feita lá que, curvada aqui, não
  ia. Corrigidos, com teste. Ficou na lista: curvar, enviar e endireitar de novo deixa as duas peças antigas no Tekla, com aviso.
- Rodada no Tekla 2025 SP4, no EST-TEKLA-01, autorizada pelo Eng. Rodrigo: 12 barras foram e voltaram iguais, caixa a até 1,0 mm e centro a até 0,6 mm. As
  barras foram tiradas, o resto do modelo ficou igual e nada foi salvo. O volume informado pelo Tekla difere até 3,2 %, com a explicação na D-3732.
- 27/12: junto com as ligações da ponte (TK.5), já na main. O perfil curvo com ligação vai inteiro, com aviso; a ponte de novo compila, sem rodada no Tekla.
- Pendência: os cortes das ligações nas pontas da barra curva.
