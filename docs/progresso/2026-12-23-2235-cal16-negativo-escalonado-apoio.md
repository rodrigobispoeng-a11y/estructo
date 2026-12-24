## 23/12/2026 — CAL.16: negativo escalonado ancorado no apoio extremo (D-2745)

- Causa: `_escalonar_negativos` (D-1735) punha a barra grossa só onde a decalada passa do MRd das finas. No apoio extremo esse trecho
  começa na própria seção do apoio, e a grossa saía reta dali, sem gancho; a conferência `descobertos` contava a barra inteira e não acusava.
- TQS (RELGER.LST × desenhos de duas obras): em 231 de 236 pontas as barras com gancho somam toda a As do apoio extremo; as outras 5 têm
  1,57 cm² para 1,62 a 1,83 cm², sem barra reta ali. Nos apoios internos, 65 de 73 têm a As inteira passando.
- Mudou no detalhe: a grossa começa antes o que faltar para as barras dali, cada uma pela fração já ancorada (9.4.2.5), cobrirem a decalada;
  passa ℓb do eixo de todo apoio em que as finas não somam a As adotada (cálculo ou mínima); e, se entra no apoio extremo, vai até a ponta
  com o gancho calculado. As bitolas finas são tentadas da mais leve à mais pesada, em vez de só a mais leve.
- Mudou na conferência: a barra principal de cima conta pela fração ancorada na ponta reta (dist/ℓb, nada antes de ℓb,mín), como o
  porta-estribo da D-1732. Embaixo nada mudou (a ponta no apoio tem a regra de 18.3.2.4).
- A regra da As adotada também atende a D-2703 (As,mín no apoio com a ponta fina), que fica para fechar com o ok visual.
- Desenho: a chamada da barra curta com um gancho só encosta do lado de dentro da perna, sem cair sobre ela nem sobre o valor da dobra.
- Medido (vigas com armadura do TQS, mesmo dimensionamento): OBRA-2 6 634 → 6 840 kg (TQS 3 850; 153 dos 206 kg em três vigas cujas
  barras já passavam muito das do TQS, V105, V128 e V132); OBRA-3 3 315 → 3 382 kg (TQS 3 277). Mudam 26 de 122 e 20 de 93 vigas; nenhum trecho novo sem cobertura.
- Testes: `tests/test_negativo_escalonado_apoio_d2745.py` (conta à mão; falham no código anterior) e os da D-1735 sem mudança.
- Pendência: ok visual do Eng. Rodrigo (muda prancha).
