#!/usr/bin/env bash
#
# GLM verifier katmani - curl testleri
#
# Onkosul:
#   1) OpenSearch ayakta      : docker compose up -d
#   2) RAG API ayakta         : uvicorn app.main:app --port 8080
#   3) Kaggle T1 + reranker ayakta (ngrok URL'leri .env'de)
#
# Sahte GLM ile denemek icin:
#   python -m uvicorn tests.mock_glm:app --port 9100
#   .env: GLM_API_URL=http://127.0.0.1:9100/v1
#
# Calistir:
#   bash tests/curl_tests.sh

set -u

API="${API:-http://127.0.0.1:8080}"

# jq varsa cikti guzellesir, yoksa ham JSON
if command -v jq >/dev/null 2>&1; then
    PRETTY="jq ."
    GET() { jq -r "$1"; }
else
    PRETTY="cat"
    GET() { cat; }
fi

baslik() {
    echo
    echo "======================================================================"
    echo "$1"
    echo "======================================================================"
}


# ============================================================
# 0. Saglik kontrolleri
# ============================================================

baslik "0a. API saglik"

curl -s "$API/health" | $PRETTY


baslik "0b. Verifier yapilandirmasi (GLM'e istek ATMAZ)"

curl -s "$API/api/v1/verifier/health" | $PRETTY


baslik "0c. Verifier canli testi (GLM'e gercek istek atar)"

curl -s "$API/api/v1/verifier/health?probe=true" | $PRETTY


# ============================================================
# 1. PASS - cevap belgelerle destekleniyor
# ============================================================
# Beklenen:
#   verification.verdict  = PASS
#   answer                = T1'in cevabi (degistirilmemis)

baslik "1. PASS senaryosu"

curl -s -X POST "$API/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
        "message": "Sözleşmenin feshi nasıl düzenlenmiştir?",
        "top_k": 5
      }' | $PRETTY


# ============================================================
# 2. FAIL - belgelerde olmayan konu
# ============================================================
# Yuklu belgelerle HIC alakasi olmayan bir soru sor.
# Beklenen:
#   verification.verdict = FAIL
#   answer               = "Yüklenen belgelerde ... yeterli bilgi
#                           bulunmamaktadır."
#   ONEMLI: uydurma bir cevap DONMEMELI.

baslik "2. FAIL senaryosu (belgelerde olmayan konu)"

curl -s -X POST "$API/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
        "message": "Mars gezegenindeki tarım yönetmeliği ne diyor?",
        "top_k": 5
      }' | $PRETTY


# ============================================================
# 3. HALLUCINATION -> NEED_REVISION -> T1 revizyonu
# ============================================================
# Belgelerde OLMAYAN spesifik bir detay istemek T1'i
# uydurmaya itiyor. GLM bunu yakalayip revizyon istemeli.
#
# Beklenen (DEBUG_RAG=true ile):
#   verification.revised          = true
#   verification.previous_verdict = NEED_REVISION
#   verification.verdict          = PASS
#
# Loglarda gorulmesi gerekenler:
#   [T1] draft generated
#   [GLM] verdict=NEED_REVISION
#   [GLM] revision requested
#   [T1] revision generated
#   [GLM] final verification=PASS

baslik "3. HALLUCINATION senaryosu (DEBUG_RAG=true ile calistir)"

curl -s -X POST "$API/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
        "message": "Fesih bildiriminin tam olarak kaç gün önceden, hangi saatte ve hangi noter aracılığıyla yapılması gerekir?",
        "top_k": 5
      }' | $PRETTY


# ============================================================
# 4. GLM KAPALI - fallback
# ============================================================
# .env icinde VERIFIER_ENABLED=false yapip API'yi yeniden baslat,
# ya da GLM_API_URL'i ulasilamayan bir adrese cevir:
#
#   GLM_API_URL=http://127.0.0.1:9999/v1
#
# Beklenen:
#   HTTP 200 (sistem COKMEZ)
#   answer               = T1'in cevabi
#   verification         = {"verifier_status": "unavailable"}
#                          ya da {"verifier_status": "disabled"}
#
# Loglarda:
#   [GLM] verifier unavailable

baslik "4. GLM kapali / erisilemez - fallback"

curl -s -w "\nHTTP_KOD: %{http_code}\n" -X POST "$API/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
        "message": "Sözleşmenin feshi nasıl düzenlenmiştir?",
        "top_k": 5
      }' | $PRETTY

echo
echo "HTTP_KOD 200 ise fallback calisiyor demektir."


# ============================================================
# 5. Streaming - SSE olaylari
# ============================================================
# Beklenen olay sirasi:
#   status       -> "Belgeler aranıyor..."
#   sources      -> kaynak listesi
#   status       -> "N bölüm bulundu, cevap yazılıyor..."
#   delta        -> token token cevap
#   done         -> uretim bitti
#   status       -> "Cevap kaynaklara karşı doğrulanıyor..."
#   verification -> verdict
#   replace      -> (sadece revizyon/FAIL durumunda) yeni cevap
#   [DONE]

baslik "5. Streaming (SSE) - dogrulama olaylari"

curl -s -N -X POST "$API/api/v1/chat/stream" \
  -H "Content-Type: application/json" \
  -d '{
        "message": "Sözleşmenin feshi nasıl düzenlenmiştir?",
        "top_k": 5
      }' | grep -E '"type": *"(status|sources|verification|replace|error)"'


# ============================================================
# 6. Bos mesaj - 400
# ============================================================

baslik "6. Bos mesaj (400 beklenir)"

curl -s -w "\nHTTP_KOD: %{http_code}\n" -X POST "$API/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{"message": "   "}' | $PRETTY


echo
echo "======================================================================"
echo "Notlar"
echo "======================================================================"
cat <<'NOT'
- verification alanini ayrintili gormek icin .env:  DEBUG_RAG=true
- Katmani tamamen kapatmak icin:                    VERIFIER_ENABLED=false
- Revizyonu kapatip sadece judge yapmak icin:       MAX_REVISIONS=0
- PASS esigini sikilastirmak icin:                  MIN_PASS_CONFIDENCE=0.7

Loglari izlemek icin uvicorn'u onplanda calistir; asamalar
[RETRIEVAL] / [RERANK] / [T1] / [GLM] etiketleriyle akar.
NOT
