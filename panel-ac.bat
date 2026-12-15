@echo off
rem Secret Levellers panelini ekranin soluna dar bir pencere olarak acar.
rem Oyuna dokunmaz, sadece ayri bir tarayici penceresi acar.
set "FILE=%~dp0secret-levellers-yan-panel.html"
start "" msedge --app="file:///%FILE:\=/%" --window-size=340,900 --window-position=0,0
