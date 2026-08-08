#!/usr/bin/env bash
# E2E del cobro con MercadoPago (sandbox): genera el link de pago REAL contra
# api.mercadopago.com, crea el pago con la tarjeta de prueba (por API), entrega
# la notificacion al webhook local y verifica que el cobro se registre solo:
#   pago registrado + deuda actualizada + recordatorio "Pago recibido por
#   MercadoPago" + evento en la auditoria.
#
# Requiere credenciales de prueba de tu cuenta de desarrollador:
#   ITN_MP_TEST_TOKEN=TEST-... ITN_MP_TEST_PUBLIC_KEY=TEST-... bash _e2e_mp.sh
#
# Modos:
#   (default)  crea el pago solo con la tarjeta de prueba (Mastercard 5031...)
#   --manual   imprime el link del checkout y espera a que pagues a mano
set -u
cd "$(dirname "$0")"
PY=.venv/Scripts/python.exe
BASE=http://127.0.0.1:8090
PUERTO=8090
TOKEN="${ITN_MP_TEST_TOKEN:-}"
PUBKEY="${ITN_MP_TEST_PUBLIC_KEY:-}"
MANUAL=0
[ "${1:-}" = "--manual" ] && MANUAL=1
ok=0; bad=0
ok()  { echo "  OK  $1"; ok=$((ok+1)); }
bad() { echo "  XX  $1"; bad=$((bad+1)); }
J()   { $PY -c "import sys,json;d=json.load(sys.stdin);print($1)"; }
MP()  { # curl a la API de MercadoPago (imprime la respuesta JSON)
  local metodo="$1" url="$2"; shift 2
  curl -s -X "$metodo" "$url" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" "$@"
}

if [ -z "$TOKEN" ] || [ -z "$PUBKEY" ]; then
  echo "Faltan ITN_MP_TEST_TOKEN e ITN_MP_TEST_PUBLIC_KEY (credenciales de prueba de MercadoPago)."
  echo "Sacas de https://www.mercadopago.com.ar/developers -> Credenciales de prueba."
  exit 2
fi

T=$(mktemp -d)
D=$(cygpath -w "$T")

# 0) conectividad con MercadoPago
C=$(curl -s -o /dev/null -w "%{http_code}" https://api.mercadopago.com/v1/payments/1)
[ "$C" = "401" ] && ok "api.mercadopago.com alcanzable (401 sin credencial = OK)" || bad "api.mercadopago.com responde $C"

# matar lo que ocupe el puerto (un server viejo de Windows puede quedar vivo)
OLDPID=$(netstat -ano | grep ":$PUERTO" | grep LISTENING | awk '{print $NF}' | head -1)
[ -n "$OLDPID" ] && taskkill //PID "$OLDPID" //F >/dev/null 2>&1

ITN_DATOS="$D" ITN_DOMAIN=localhost ITN_SUPERADMIN=super ITN_SUPERADMIN_CLAVE=clave-super-segura \
  $PY main.py --web --port $PUERTO >"$T/server.log" 2>&1 &
for i in $(seq 1 30); do
  curl -s -o /dev/null "$BASE/api/superadmin/auth" && break
  sleep 1
done

# 1) sesion + token de MP en Cobranza
S=$(curl -s -X POST $BASE/api/superadmin/login -H "Content-Type: application/json" -H "Host: localhost" \
  -d '{"usuario":"super","clave":"clave-super-segura"}' | $PY -c "import sys,json;print(json.load(sys.stdin).get('sesion',''))")
[ -n "$S" ] && ok "login del panel" || bad "login del panel"
curl -s -X PUT $BASE/api/superadmin/pagos-config -H "Host: localhost" -H "x-itn-sesion: $S" \
  -H "Content-Type: application/json" -d "{\"tipo\":\"mercadopago\",\"mp_token\":\"$TOKEN\"}" \
  | grep -q '"configurado":true' && ok "token de prueba configurado en Cobranza" || bad "configuracion del token"

# 2) negocio de prueba con deuda de 1 mes ($15.000)
curl -s -X POST $BASE/api/superadmin/tenants -H "Host: localhost" -H "x-itn-sesion: $S" \
  -H "Content-Type: application/json" \
  -d '{"slug":"e2e-mp","nombre":"E2E MercadoPago","email":"e2e@test.com","clave":"Clave-Compleja-2026!","precio":15000}' >/dev/null
TID=$($PY -c "
import os, sqlite3, datetime
os.environ['ITN_DATOS'] = r'$D'
import saas
t = next(x for x in saas.listar() if x['slug'] == 'e2e-mp')
c = saas._conn()
desde = (datetime.date.today().replace(day=1) - datetime.timedelta(days=1)).replace(day=1).isoformat()
c.execute('UPDATE tenants SET desde = ? WHERE id = ?', (desde, t['id']))
c.commit(); c.close()
print(t['id'])
")
[ -n "$TID" ] && ok "negocio de prueba $TID con deuda \$15.000" || bad "no se pudo crear el negocio"
DEUDA=$($PY -c "
import os
os.environ['ITN_DATOS'] = r'$D'
import saas
t = next(x for x in saas.listar() if x['id'] == '$TID')
print(int(t['deuda']))
")
[ "$DEUDA" = "15000" ] && ok "deuda inicial \$15.000" || bad "deuda inicial $DEUDA (esperaba 15000)"

# 3) link de pago REAL (preferencia en el sandbox de MercadoPago)
LINK=$(curl -s -X POST $BASE/api/superadmin/tenants/$TID/link-pago -H "Host: localhost" -H "x-itn-sesion: $S")
URL=$(echo "$LINK" | $PY -c "import sys,json;print(json.load(sys.stdin).get('url',''))")
echo "$URL" | grep -q "mercadopago" && ok "link de pago generado en MercadoPago" || { bad "link de pago: $LINK" | head -c 300; echo; }

if [ "$MANUAL" = "1" ]; then
  echo
  echo "  ▶ Pagá en el checkout de prueba (tarjeta 5031 7557 3453 0604, CVV 123, venc. futuro):"
  echo "    $URL"
  echo "  Esperando el pago (hasta 4 minutos)..."
  PAYID=""
  for i in $(seq 1 48); do
    sleep 5
    R=$(MP GET "https://api.mercadopago.com/v1/payments/search?external_reference=$TID")
    PAYID=$(echo "$R" | $PY -c "
import sys,json
try:
    r=json.load(sys.stdin).get('results') or []
    a=[p for p in r if p.get('status')=='approved']
    print(a[0]['id'] if a else '')
except Exception:
    print('')
")
    [ -n "$PAYID" ] && break
  done
  [ -n "$PAYID" ] && ok "pago aprobado detectado (id $PAYID)" || bad "no se detecto el pago a tiempo"
else
  # 3b) crear el pago con la tarjeta de prueba por API
  CT=$(curl -s -X POST "https://api.mercadopago.com/v1/card_tokens?public_key=$PUBKEY" \
    -H "Content-Type: application/json" \
    -d '{"card_number":"5031755734530604","expiration_month":"12","expiration_year":"2030","security_code":"123","cardholder":{"name":"APRO","identification":{"type":"DNI","number":"12345678"}}}')
  CTID=$(echo "$CT" | $PY -c "import sys,json;print(json.load(sys.stdin).get('id',''))")
  [ -n "$CTID" ] && ok "card token de la tarjeta de prueba" || bad "card token: $(echo "$CT" | head -c 200)"
  PAGO=$(curl -s -X POST https://api.mercadopago.com/v1/payments \
    -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -d "{\"token\":\"$CTID\",\"transaction_amount\":15000,\"installments\":1,\"payment_method_id\":\"master\",\"description\":\"Mensualidad de E2E MercadoPago\",\"external_reference\":\"$TID\",\"payer\":{\"email\":\"comprador@test.com\"},\"notification_url\":\"http://127.0.0.1:$PUERTO/api/pagos/mercadopago/notificacion\"}")
  PAYID=$(echo "$PAGO" | $PY -c "import sys,json;print(json.load(sys.stdin).get('id',''))")
  EST=$(echo "$PAGO" | $PY -c "import sys,json;print(json.load(sys.stdin).get('status',''))")
  [ "$EST" = "approved" ] && ok "pago aprobado en MercadoPago (id $PAYID)" || bad "pago $EST: $(echo "$PAGO" | head -c 300)"
fi

# 4) entregar la notificacion al webhook local (MP no alcanza localhost)
if [ -n "$PAYID" ]; then
  R=$(curl -s -X POST $BASE/api/pagos/mercadopago/notificacion -H "Content-Type: application/json" \
    -d "{\"type\":\"payment\",\"data\":{\"id\":\"$PAYID\"}}")
  echo "$R" | grep -q '"estado":"aprobado"' && ok "webhook proceso el pago" || bad "webhook: $R"
fi

# 5) verificacion final
if [ -n "$PAYID" ]; then
  $PY -c "
import os
os.environ['ITN_DATOS'] = r'$D'
import saas
t = next(x for x in saas.listar() if x['id'] == '$TID')
assert t['deuda'] == 0.0, t['deuda']
assert t['pagos_n'] == 1 and t['pagos_total'] == 15000.0, t
recs = saas.recordatorios_de(t['id'])
assert len(recs) == 1, recs
assert 'Pago recibido por MercadoPago' in recs[0]['mensaje'], recs[0]['mensaje']
assert '$PAYID' in recs[0]['mensaje'], recs[0]['mensaje']
evs = [e for e in saas.eventos_con_fallidos(50)['eventos'] if 'MercadoPago' in e.get('detalle','')]
assert evs, 'sin evento de MercadoPago en la auditoria'
print('  OK  cobro registrado solo: deuda 0 · 1 pago \$15.000 · recordatorio con el id MP · evento en auditoria')
" 2>&1 | grep "  OK" || bad "verificacion final"
fi

# cleanup: matar el server (por puerto, el PID de bash no es el de Windows)
taskkill //PID $! //F >/dev/null 2>&1
OLDPID=$(netstat -ano | grep ":$PUERTO" | grep LISTENING | awk '{print $NF}' | head -1)
[ -n "$OLDPID" ] && taskkill //PID "$OLDPID" //F >/dev/null 2>&1
rm -rf "$T"
echo
echo "== $ok OK / $bad fallos =="
[ $bad -eq 0 ] || exit 1
