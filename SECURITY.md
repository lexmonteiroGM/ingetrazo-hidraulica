# Segurança e privacidade

Esta extensão roda **dentro** do IngeTrazo, na sua máquina.

- não faz chamadas de rede;
- não envia dados para servidor nenhum;
- grava arquivos apenas na **pasta do documento `.igz`** (ou em Documentos,
  se o documento nunca foi salvo).

A página `ListaMateriais.html` roda no navegador, também sem rede:
os arquivos são carregados por você. Os preços editados ficam no
`localStorage` do navegador.

Se você encontrar um problema de segurança, abra uma issue descrevendo o
caso — ou, se envolver dados de projeto, entre em contato em particular.
