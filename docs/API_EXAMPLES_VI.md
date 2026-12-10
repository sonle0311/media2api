# Media2API: ví dụ gọi API

Ví dụ `curl` cho tạo ảnh, sửa ảnh và tạo video. Danh sách model xem [MODELS_VI.md](MODELS_VI.md). Quay lại [README](../README.md).

## 📡 Ví dụ sử dụng API (cần dùng streaming)

> Ngoài các ví dụ `OpenAI-compatible` bên dưới, dịch vụ cũng hỗ trợ định dạng chính thức của Gemini:
> - `POST /v1beta/models/{model}:generateContent`
> - `POST /models/{model}:generateContent`
> - `POST /v1beta/models/{model}:streamGenerateContent`
> - `POST /models/{model}:streamGenerateContent`
>
> Định dạng chính thức của Gemini hỗ trợ các cách xác thực sau:
> - `Authorization: Bearer <api_key>`
> - `x-goog-api-key: <api_key>`
> - `?key=<api_key>`
>
> Body yêu cầu ảnh chính thức của Gemini đã được hỗ trợ:
> - `systemInstruction`
> - `contents[].parts[].text`
> - `contents[].parts[].inlineData`
> - `contents[].parts[].fileData.fileUri`
> - `generationConfig.responseModalities`
> - `generationConfig.imageConfig.aspectRatio`
> - `generationConfig.imageConfig.imageSize`

### Gemini chính thức generateContent (tạo ảnh từ văn bản)

> Đã thử thực tế thành công bằng Token thật.
> Nếu cần trả về dạng streaming, thay đường dẫn bằng `:streamGenerateContent?alt=sse`.

```bash
curl -X POST "http://localhost:8000/models/gemini-3.1-flash-image:generateContent" \
  -H "x-goog-api-key: han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "systemInstruction": {
      "parts": [
        {
          "text": "Return an image only."
        }
      ]
    },
    "contents": [
      {
        "role": "user",
        "parts": [
          {
            "text": "Một quả táo đỏ đặt trên bàn gỗ, ánh sáng studio, nền tối giản"
          }
        ]
      }
    ],
    "generationConfig": {
      "responseModalities": ["IMAGE"],
      "imageConfig": {
        "aspectRatio": "1:1",
        "imageSize": "1K"
      }
    }
  }'
```

### Tạo ảnh từ văn bản

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemini-3.1-flash-image-landscape",
    "messages": [
      {
        "role": "user",
        "content": "Một chú mèo dễ thương đang chơi trong khu vườn"
      }
    ],
    "stream": true
  }'
```

### Tạo ảnh từ ảnh

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gemini-3.1-flash-image-landscape",
    "messages": [
      {
        "role": "user",
        "content": [
          {
            "type": "text",
            "text": "Biến bức ảnh này thành phong cách tranh màu nước"
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_encoded_image>"
            }
          }
        ]
      }
    ],
    "stream": true
  }'
```

### Tạo video từ văn bản

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "veo-3.1-fast-8s-landscape",
    "messages": [
      {
        "role": "user",
        "content": "Một chú mèo con đuổi bướm trên bãi cỏ"
      }
    ],
    "stream": true
  }'
```

### Tạo video từ khung đầu và khung cuối

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "veo-3.1-fast-i2v-4s-landscape",
    "messages": [
      {
        "role": "user",
        "content": [
          {
            "type": "text",
            "text": "Chuyển cảnh từ ảnh thứ nhất sang ảnh thứ hai"
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_khung_dau>"
            }
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_khung_cuoi>"
            }
          }
        ]
      }
    ],
    "stream": true
  }'
```

### Tạo video từ nhiều ảnh

> `R2V` sẽ được máy chủ tự ghép thành body yêu cầu video phiên bản mới, bên gọi vẫn dùng đầu vào tương thích OpenAI như bình thường.
> Máy chủ tự ánh xạ `R2V` ngang sang khoá model upstream `*_landscape` mới nhất.
> Hiện truyền tối đa **3 ảnh tham chiếu**.

```bash
curl -X POST "http://localhost:8000/v1/chat/completions" \
  -H "Authorization: Bearer han1234" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "veo-3.1-fast-r2v-8s-portrait",
    "messages": [
      {
        "role": "user",
        "content": [
          {
            "type": "text",
            "text": "Dựa trên nhân vật và bối cảnh của ba ảnh tham chiếu, tạo một video dọc với chuyển động camera tiến lại gần mượt mà"
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_anh_tham_chieu_1>"
            }
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_anh_tham_chieu_2>"
            }
          },
          {
            "type": "image_url",
            "image_url": {
              "url": "data:image/jpeg;base64,<base64_anh_tham_chieu_3>"
            }
          }
        ]
      }
    ],
    "stream": true
  }'
```

