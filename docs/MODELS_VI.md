# Media2API: danh sách model

Tài liệu đầy đủ về model ảnh và video. Danh sách thật của máy chủ bạn đang chạy lấy bằng `GET /v1/models` và `GET /v1/models/aliases`. Quay lại [README](../README.md).

## 📋 Model được hỗ trợ

### Tạo ảnh

Hiện tại `/v1/models` và `/models` của Gemini công bố ba dòng model ảnh là Nano Banana 3, Nano Banana 2.1 và Nano Banana 2 Lite, tổng cộng 45 biến thể theo tỷ lệ và độ phân giải. Các tên `gemini-3.1-flash-image-*` đã có vẫn được giữ, và gọi tới Nano Banana 2.1 mới (`BELUGA`). Tên Pro cũ `gemini-3.0-pro-image-*` vẫn gọi tới Nano Banana Pro (`GEM_PIX_2`) nhưng không xuất hiện trong danh sách model. Các model Imagen cũ đã ngừng hỗ trợ; khi model không tồn tại thì không quay về các trường upstream cũ.

| Tên công khai hiện tại | Độ phân giải | Tỷ lệ |
|---|---:|---:|
| `gemini-3.1-flash-image-landscape` | Mặc định | Ngang |
| `gemini-3.1-flash-image-portrait` | Mặc định | Dọc |
| `gemini-3.1-flash-image-square` | Mặc định | Vuông |
| `gemini-3.1-flash-image-four-three` | Mặc định | Ngang 4:3 |
| `gemini-3.1-flash-image-three-four` | Mặc định | Dọc 3:4 |
| `gemini-3.1-flash-image-landscape-2k` | 2K | Ngang |
| `gemini-3.1-flash-image-portrait-2k` | 2K | Dọc |
| `gemini-3.1-flash-image-square-2k` | 2K | Vuông |
| `gemini-3.1-flash-image-four-three-2k` | 2K | Ngang 4:3 |
| `gemini-3.1-flash-image-three-four-2k` | 2K | Dọc 3:4 |
| `gemini-3.1-flash-image-landscape-4k` | 4K | Ngang |
| `gemini-3.1-flash-image-portrait-4k` | 4K | Dọc |
| `gemini-3.1-flash-image-square-4k` | 4K | Vuông |
| `gemini-3.1-flash-image-four-three-4k` | 4K | Ngang 4:3 |
| `gemini-3.1-flash-image-three-four-4k` | 4K | Dọc 3:4 |

Nano Banana 2 Lite dùng `gemini-3.1-flash-lite-image-*`, hậu tố tỷ lệ và độ phân giải giống bảng trên, ví dụ `gemini-3.1-flash-lite-image-landscape`, `gemini-3.1-flash-lite-image-portrait-2k`, `gemini-3.1-flash-lite-image-square-4k`. Cũng hỗ trợ tên rút gọn `gemini-3.1-flash-lite-image` đi kèm các tham số `aspectRatio` / `imageSize`.

Các biến thể 2K/4K được tạo bằng cách phóng to chất lượng cao sau khi tạo, không có nghĩa là Lite xuất trực tiếp các độ phân giải này. Chương trình chính gửi rõ ràng model, tỷ lệ và ảnh tham chiếu qua RPC ảnh; giải captcha bằng trình duyệt và bằng dịch vụ bên thứ ba đều chỉ cung cấp captcha. Chế độ `browser` / `personal` không cần khoá của dịch vụ giải captcha bên thứ ba; các yêu cầu tạo ảnh, tải lên, phóng to và video lấy captcha theo action cần thiết. Lite sẽ không tự động chuyển sang model ảnh khác.

Nano Banana 3 (Google công bố 8/12/2026, khóa Flow `BELUGA_THINKING_MED`) dùng `gemini-nano-banana-3-*`, cùng hậu tố tỷ lệ và độ phân giải như bảng trên, ví dụ `gemini-nano-banana-3-landscape` hay `gemini-nano-banana-3-portrait-2k`; gọi gọn bằng `gemini-nano-banana-3` kèm `generationConfig.imageConfig`. Mặc định ra 1K, 2K/4K cũng bằng cách phóng to như các dòng khác. Các khả năng mới của Nano Banana 3 trong Flow (nền trong suốt, tách lớp, phóng tới 8K, trình sửa ảnh, Flow Tools, đến 14 ảnh tham chiếu) chưa được gateway hỗ trợ; gateway hiện chỉ tạo ảnh từ văn bản và ảnh tham chiếu như các dòng khác. Đã thử thật ngày 9/12/2026 trên một tài khoản Ultra: 1K 16:9 ra 2720×1530, 2K 9:16 ra 1536×2688.

### Tạo video

Hiện tại `/v1/models` và `/models` của Gemini chỉ công bố các dòng model hiện hành của Flow. Các tên model cũ có dấu gạch dưới vẫn tương thích nhưng không còn xuất hiện trong danh sách model.

| Tên công khai hiện tại | Dòng model upstream | Khả năng |
|---|---|---|
| `veo-3.1-lite` / `veo-3.1-fast` / `veo-3.1-quality` / `omni-1.2-flash` | Model mặc định hiện tại | Tạo video ngang 8 giây từ văn bản |
| `veo-3.1-lite-{4,6,8}s-{landscape,portrait}` | Veo 3.1 - Lite | Tạo video từ văn bản |
| `veo-3.1-lite-lower-priority[-i2v|-r2v]-{4,6,8}s-{landscape,portrait}` | Veo 3.1 - Lite [Lower Priority] (`*_low_priority`, bảng model của Flow không có giá credit; đo thực tế 4 lần tạo số dư không đổi, mất 49–149 giây). Chỉ tài khoản chủ gói (người trả gói Ultra) chạy được: gateway chỉ giao cho tài khoản được đánh dấu "Chủ gói" ở Token → Chi tiết | Video từ văn bản / từ ảnh / từ ảnh tham chiếu |
| `veo-3.1-fast-{4,6,8}s-{landscape,portrait}` | Veo 3.1 - Fast | Tạo video từ văn bản |
| `veo-3.1-quality-{4,6,8}s-{landscape,portrait}` | Veo 3.1 - Quality | Tạo video từ văn bản |
| `omni-1.2-flash-{3..15}s-{landscape,portrait}` | Omni 1.2 Flash (`macaron_cookie`) | Video từ văn bản / từ ảnh tham chiếu |
| `omni-1.2-flash[-360p]-i2v-{3..15}s-{landscape,portrait}` | Omni 1.2 Flash Frames (`macaron_cookie_i2v[_fl]_Ns`) | Tạo video từ khung đầu hoặc từ khung đầu và khung cuối (khung đầu và cuối chỉ có ở 3–10 giây, 11–15 giây chỉ nhận khung đầu; 360p tốn 1/3 credit) |
| `omni-1.1-flash-{4,6,8,10}s-{landscape,portrait}` | Omni 1.1 Flash (`abra`, upstream ngừng ngày 2026-12-05) | Video từ văn bản / từ ảnh tham chiếu |
| `veo-3.1-{lite,fast,quality}-i2v-{4,6}s-{landscape,portrait}` | Veo 3.1 | Video từ khung đầu / khung đầu và khung cuối |
| `veo-3.1-{lite,fast}-r2v-8s-{landscape,portrait}` | Veo 3.1 | Video từ nhiều ảnh tham chiếu |
| `omni-1.2-flash-extend-{3..10}s-{landscape,portrait}` | Omni 1.2 Flash (`macaron_cookie_extend_Ns`) | Nối dài video (thêm N giây, 720p) |
| `omni-1.2-flash-edit-{3..15}s-{landscape,portrait}` | Omni 1.2 Flash (`macaron_cookie_edit`) | Sửa video (viết lại toàn bộ video, 720p) |

Dấu ngoặc nhọn trong bảng nghĩa là chọn một trong các giá trị. Ví dụ `veo-3.1-fast-{4,6,8}s-{landscape,portrait}` gồm các tổ hợp 4/6/8 giây với ngang/dọc.

#### Omni 1.2 Flash

`Omni 1.2 Flash` là model video mặc định hiện tại của Flow (đo thực tế ngày 2026-11-08), hỗ trợ cả tạo video từ văn bản và video từ ảnh tham chiếu. Bên gọi dùng cùng một bộ tên model, dịch vụ tự chọn chế độ tạo tuỳ theo yêu cầu có chứa ảnh hay không:

- `omni-1.2-flash` là bí danh mặc định của `omni-1.2-flash-8s-landscape`.
- Tên model đầy đủ là `omni-1.2-flash-{3..15}s-{landscape,portrait}`, có thể chọn 3–15 giây và hướng ngang hoặc dọc, ví dụ `omni-1.2-flash-15s-landscape`.
- Tài khoản không có gói đăng ký hỗ trợ 3–10 giây; 11–15 giây (cả ngang lẫn dọc) cần gói Google AI Plus, Pro hoặc Ultra, xem [phạm vi hỗ trợ chính thức của Flow](https://support.google.com/flow/answer/16352836?hl=en).
- Chỉ truyền văn bản thì dùng chế độ tạo video từ văn bản; truyền 1–3 ảnh `image_url` thì dùng chế độ video từ ảnh tham chiếu.
- Thời lượng và hướng khung hình được chỉ định bằng tên model, không cần truyền thêm tham số cùng tên.
- Thế hệ trước `omni-1.1-flash` (`abra`) đã được upstream đánh dấu ngừng ngày 2026-12-05, trước thời điểm đó vẫn gọi được.

Ví dụ yêu cầu video từ ảnh tham chiếu:

```json
{
  "model": "omni-1.2-flash-8s-landscape",
  "messages": [
    {
      "role": "user",
      "content": [
        { "type": "text", "text": "Cho nhân vật trong khung hình xoay người tự nhiên và nhìn vào camera" },
        {
          "type": "image_url",
          "image_url": {
            "url": "data:image/jpeg;base64,<base64_anh_tham_chieu>"
          }
        }
      ]
    }
  ],
  "stream": true
}
```

#### Tên cũ vẫn dùng được: tạo video từ văn bản (T2V - Text to Video)
⚠️ **Không hỗ trợ tải ảnh lên**

| Tên model | Mô tả | Hướng |
|---------|---------|--------|
| `veo_3_1_t2v_fast_portrait` | Tạo video từ văn bản | Dọc |
| `veo_3_1_t2v_fast_landscape` | Tạo video từ văn bản | Ngang |
| `veo_3_1_t2v_fast_portrait_ultra` | Tạo video từ văn bản | Dọc |
| `veo_3_1_t2v_fast_ultra` | Tạo video từ văn bản | Ngang |
| `veo_3_1_t2v_fast_portrait_ultra_relaxed` | Tạo video từ văn bản | Dọc |
| `veo_3_1_t2v_fast_ultra_relaxed` | Tạo video từ văn bản | Ngang |
| `veo_3_1_t2v_portrait` | Tạo video từ văn bản | Dọc |
| `veo_3_1_t2v_landscape` | Tạo video từ văn bản | Ngang |
| `veo_3_1_t2v_landscape_4s` | Tạo video từ văn bản 4 giây | Ngang |
| `veo_3_1_t2v_portrait_4s` | Tạo video từ văn bản 4 giây | Dọc |
| `veo_3_1_t2v_landscape_6s` | Tạo video từ văn bản 6 giây | Ngang |
| `veo_3_1_t2v_portrait_6s` | Tạo video từ văn bản 6 giây | Dọc |
| `veo_3_1_t2v_fast_landscape_4s` | Tạo video từ văn bản Fast 4 giây | Ngang |
| `veo_3_1_t2v_fast_portrait_4s` | Tạo video từ văn bản Fast 4 giây | Dọc |
| `veo_3_1_t2v_fast_landscape_6s` | Tạo video từ văn bản Fast 6 giây | Ngang |
| `veo_3_1_t2v_fast_portrait_6s` | Tạo video từ văn bản Fast 6 giây | Dọc |
| `veo_3_1_t2v_lite_portrait` | Tạo video từ văn bản Lite | Dọc |
| `veo_3_1_t2v_lite_landscape` | Tạo video từ văn bản Lite | Ngang |
| `veo_3_1_t2v_lite_4s_portrait` | Tạo video từ văn bản Lite 4 giây | Dọc |
| `veo_3_1_t2v_lite_4s_landscape` | Tạo video từ văn bản Lite 4 giây | Ngang |
| `veo_3_1_t2v_lite_6s_portrait` | Tạo video từ văn bản Lite 6 giây | Dọc |
| `veo_3_1_t2v_lite_6s_landscape` | Tạo video từ văn bản Lite 6 giây | Ngang |

#### Tên cũ vẫn dùng được: model khung đầu và khung cuối (I2V - Image to Video)
📸 **Hỗ trợ 1-2 ảnh: 1 ảnh làm khung đầu, 2 ảnh làm khung đầu và khung cuối**

> 💡 **Tự động thích ứng**: hệ thống tự chọn model_key tương ứng theo số lượng ảnh
> - **Chế độ một khung** (1 ảnh): dùng khung đầu để tạo video
> - **Chế độ hai khung** (2 ảnh): dùng khung đầu + khung cuối để tạo video chuyển cảnh
> - `veo_3_1_i2v_lite_*` chỉ hỗ trợ **1 ảnh** khung đầu
> - `veo_3_1_interpolation_lite_*` chỉ hỗ trợ **2 ảnh** khung đầu và khung cuối

| Tên model | Mô tả | Hướng |
|---------|---------|--------|
| `veo_3_1_i2v_s_fast_portrait_fl` | Tạo video từ ảnh | Dọc |
| `veo_3_1_i2v_s_fast_fl` | Tạo video từ ảnh | Ngang |
| `veo_3_1_i2v_s_fast_portrait_ultra_fl` | Tạo video từ ảnh | Dọc |
| `veo_3_1_i2v_s_fast_ultra_fl` | Tạo video từ ảnh | Ngang |
| `veo_3_1_i2v_s_fast_portrait_ultra_relaxed` | Tạo video từ ảnh | Dọc |
| `veo_3_1_i2v_s_fast_ultra_relaxed` | Tạo video từ ảnh | Ngang |
| `veo_3_1_i2v_s_portrait` | Tạo video từ ảnh | Dọc |
| `veo_3_1_i2v_s_landscape` | Tạo video từ ảnh | Ngang |
| `veo_3_1_i2v_s_landscape_4s` | Tạo video từ ảnh 4 giây | Ngang |
| `veo_3_1_i2v_s_portrait_4s` | Tạo video từ ảnh 4 giây | Dọc |
| `veo_3_1_i2v_s_landscape_6s` | Tạo video từ ảnh 6 giây | Ngang |
| `veo_3_1_i2v_s_portrait_6s` | Tạo video từ ảnh 6 giây | Dọc |
| `veo_3_1_i2v_s_fast_landscape_4s_fl` | Tạo video từ ảnh Fast 4 giây | Ngang |
| `veo_3_1_i2v_s_fast_portrait_4s_fl` | Tạo video từ ảnh Fast 4 giây | Dọc |
| `veo_3_1_i2v_s_fast_landscape_6s_fl` | Tạo video từ ảnh Fast 6 giây | Ngang |
| `veo_3_1_i2v_s_fast_portrait_6s_fl` | Tạo video từ ảnh Fast 6 giây | Dọc |
| `veo_3_1_i2v_lite_portrait` | Tạo video từ ảnh Lite (chỉ khung đầu) | Dọc |
| `veo_3_1_i2v_lite_landscape` | Tạo video từ ảnh Lite (chỉ khung đầu) | Ngang |
| `veo_3_1_i2v_lite_4s_portrait` | Tạo video từ ảnh Lite 4 giây (chỉ khung đầu) | Dọc |
| `veo_3_1_i2v_lite_4s_landscape` | Tạo video từ ảnh Lite 4 giây (chỉ khung đầu) | Ngang |
| `veo_3_1_i2v_lite_6s_portrait` | Tạo video từ ảnh Lite 6 giây (chỉ khung đầu) | Dọc |
| `veo_3_1_i2v_lite_6s_landscape` | Tạo video từ ảnh Lite 6 giây (chỉ khung đầu) | Ngang |
| `veo_3_1_interpolation_lite_portrait` | Tạo video từ ảnh Lite (chuyển cảnh khung đầu-cuối) | Dọc |
| `veo_3_1_interpolation_lite_landscape` | Tạo video từ ảnh Lite (chuyển cảnh khung đầu-cuối) | Ngang |
| `veo_3_1_interpolation_lite_4s_portrait` | Tạo video từ ảnh Lite 4 giây (chuyển cảnh khung đầu-cuối) | Dọc |
| `veo_3_1_interpolation_lite_4s_landscape` | Tạo video từ ảnh Lite 4 giây (chuyển cảnh khung đầu-cuối) | Ngang |
| `veo_3_1_interpolation_lite_6s_portrait` | Tạo video từ ảnh Lite 6 giây (chuyển cảnh khung đầu-cuối) | Dọc |
| `veo_3_1_interpolation_lite_6s_landscape` | Tạo video từ ảnh Lite 6 giây (chuyển cảnh khung đầu-cuối) | Ngang |

#### Tên cũ vẫn dùng được: tạo video từ nhiều ảnh (R2V - Reference Images to Video)
🖼️ **Hỗ trợ nhiều ảnh**

> **Cập nhật 2026-03-06**
>
> - Đã đồng bộ body yêu cầu video `R2V` mới của upstream
> - `textInput` đã chuyển sang `structuredPrompt.parts`
> - Cấp cao nhất thêm `mediaGenerationContext.batchId`
> - Cấp cao nhất thêm `useV2ModelConfig: true`
> - Các model `R2V` ngang / dọc dùng chung một body yêu cầu mới
> - `videoModelKey` upstream của `R2V` ngang đã chuyển sang dạng `*_landscape`
> - Theo giao thức upstream hiện tại, `referenceImages` hiện truyền tối đa **3 ảnh**

| Tên model | Mô tả | Hướng |
|---------|---------|--------|
| `veo_3_1_r2v_fast_portrait` | Tạo video từ ảnh | Dọc |
| `veo_3_1_r2v_fast_landscape` | Tạo video từ ảnh | Ngang |
| `veo_3_1_r2v_fast_portrait_ultra` | Tạo video từ ảnh | Dọc |
| `veo_3_1_r2v_fast_landscape_ultra` | Tạo video từ ảnh | Ngang |
| `veo_3_1_r2v_fast_portrait_ultra_relaxed` | Tạo video từ ảnh | Dọc |
| `veo_3_1_r2v_fast_landscape_ultra_relaxed` | Tạo video từ ảnh | Ngang |

#### Tên cũ vẫn dùng được: model nâng độ phân giải video (Upsample)

Các model này không gọi trực tiếp khoá upsampler của upstream, mà trước hết dùng model Veo 3.1 thông thường tương ứng để tạo video, rồi gửi yêu cầu nâng lên 1080P/4K.

| Tên model | Mô tả | Đầu ra |
|---------|---------|--------|
| `veo_3_1_t2v_landscape_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_portrait_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_landscape_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_t2v_portrait_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_t2v_landscape_4s_4k` | Nâng độ phân giải video từ văn bản 4 giây | 4K |
| `veo_3_1_t2v_portrait_4s_4k` | Nâng độ phân giải video từ văn bản 4 giây | 4K |
| `veo_3_1_t2v_landscape_4s_1080p` | Nâng độ phân giải video từ văn bản 4 giây | 1080P |
| `veo_3_1_t2v_portrait_4s_1080p` | Nâng độ phân giải video từ văn bản 4 giây | 1080P |
| `veo_3_1_t2v_landscape_6s_4k` | Nâng độ phân giải video từ văn bản 6 giây | 4K |
| `veo_3_1_t2v_portrait_6s_4k` | Nâng độ phân giải video từ văn bản 6 giây | 4K |
| `veo_3_1_t2v_landscape_6s_1080p` | Nâng độ phân giải video từ văn bản 6 giây | 1080P |
| `veo_3_1_t2v_portrait_6s_1080p` | Nâng độ phân giải video từ văn bản 6 giây | 1080P |
| `veo_3_1_t2v_fast_portrait_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_fast_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_fast_portrait_ultra_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_fast_ultra_4k` | Nâng độ phân giải video từ văn bản | 4K |
| `veo_3_1_t2v_fast_portrait_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_t2v_fast_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_t2v_fast_portrait_ultra_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_t2v_fast_ultra_1080p` | Nâng độ phân giải video từ văn bản | 1080P |
| `veo_3_1_i2v_s_fast_portrait_ultra_fl_4k` | Nâng độ phân giải video từ ảnh | 4K |
| `veo_3_1_i2v_s_fast_ultra_fl_4k` | Nâng độ phân giải video từ ảnh | 4K |
| `veo_3_1_i2v_s_fast_portrait_ultra_fl_1080p` | Nâng độ phân giải video từ ảnh | 1080P |
| `veo_3_1_i2v_s_fast_ultra_fl_1080p` | Nâng độ phân giải video từ ảnh | 1080P |
| `veo_3_1_i2v_s_landscape_4k` | Nâng độ phân giải video từ ảnh | 4K |
| `veo_3_1_i2v_s_portrait_4k` | Nâng độ phân giải video từ ảnh | 4K |
| `veo_3_1_i2v_s_landscape_1080p` | Nâng độ phân giải video từ ảnh | 1080P |
| `veo_3_1_i2v_s_portrait_1080p` | Nâng độ phân giải video từ ảnh | 1080P |
| `veo_3_1_i2v_s_landscape_4s_4k` | Nâng độ phân giải video từ ảnh 4 giây | 4K |
| `veo_3_1_i2v_s_portrait_4s_4k` | Nâng độ phân giải video từ ảnh 4 giây | 4K |
| `veo_3_1_i2v_s_landscape_4s_1080p` | Nâng độ phân giải video từ ảnh 4 giây | 1080P |
| `veo_3_1_i2v_s_portrait_4s_1080p` | Nâng độ phân giải video từ ảnh 4 giây | 1080P |
| `veo_3_1_i2v_s_landscape_6s_4k` | Nâng độ phân giải video từ ảnh 6 giây | 4K |
| `veo_3_1_i2v_s_portrait_6s_4k` | Nâng độ phân giải video từ ảnh 6 giây | 4K |
| `veo_3_1_i2v_s_landscape_6s_1080p` | Nâng độ phân giải video từ ảnh 6 giây | 1080P |
| `veo_3_1_i2v_s_portrait_6s_1080p` | Nâng độ phân giải video từ ảnh 6 giây | 1080P |
| `veo_3_1_r2v_fast_portrait_ultra_4k` | Nâng độ phân giải video nhiều ảnh | 4K |
| `veo_3_1_r2v_fast_landscape_ultra_4k` | Nâng độ phân giải video nhiều ảnh | 4K |
| `veo_3_1_r2v_fast_portrait_ultra_1080p` | Nâng độ phân giải video nhiều ảnh | 1080P |
| `veo_3_1_r2v_fast_landscape_ultra_1080p` | Nâng độ phân giải video nhiều ảnh | 1080P |

