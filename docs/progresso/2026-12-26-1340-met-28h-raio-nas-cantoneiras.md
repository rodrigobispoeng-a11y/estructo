## 26/12/2026 — MET.28h: raio do canto do recorte nas cantoneiras e na chapa de topo

- Data: 26/12/2026. Item: MET.28h.
- Junta a MET.28f (#2516) e o nó de treliça (#2580), que conflitavam em nove arquivos.
- `_recortes` e `_recortar` (`geometria/ligacoes_metalicas.py`) levam o raio, então a chapa simples, as cantoneiras e a chapa de topo em viga com viga têm o mesmo
  campo «Raio do canto» e a mesma sugestão. O «Importar ligações» leva o raio calculado. No CNC o canto sai como arco nas três.
- Teste com conta à mão: num canto de raio 20 sobram (400 − 100π) · 4,3 = 369 mm³ de alma.
- Pendência: no Tekla o canto ainda vai vivo (MET.28i).
- Revisão independente, corrigido: o comprimento da solda dos tubos caía no campo errado do símbolo; a viga U ligada a outra viga só oferece a chapa simples na
  calculadora do projeto, e o motivo de não caber volta a ser o dela.
- Fica aberto: com recorte digitado no limite, o arco pode entrar poucos mm² na mesa da viga de apoio; com o recorte automático não.
- Capturas: `docs/capturas/met28h-*.png`.
