# HappyWan 视频生成 API 参考（阿里云百炼）

Source: https://help.aliyun.com/zh/model-studio/happywan-video-generation-api-reference (read 2026-12-11). Text extracted from the page's HTML; markup removed, wording unchanged.

```text
说明 HappyWan 系列模型仅支持业务空间专属域名（ {WorkspaceId}.{region}.maas.aliyuncs.com ）调用，不支持 DashScope 域名（ dashscope.aliyuncs.com ）。本文的示例代码适用于北京地域，调用前请将 {WorkspaceId} 替换为真实的 业务空间 ID 。
 HTTP 调用 
 视频生成任务耗时较长，API 采用异步调用。调用流程包含“创建任务 → 轮询获取”两个步骤。
 步骤 1：创建任务获取任务 ID 
 北京
 POST https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 新加坡
 POST https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 日本（东京）
 POST https://{WorkspaceId}.ap-northeast-1.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 德国（法兰克福）
 POST https://{WorkspaceId}.eu-central-1.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 美国（弗吉尼亚）
 POST https://{WorkspaceId}.us-east-1.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 中国香港
 POST https://{WorkspaceId}.cn-hongkong.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis 
 说明 
 创建成功后，使用返回的 task_id 查询结果，查询有效期为 24 小时。不要重复创建任务，轮询获取即可。
 请求参数 
 请求头（Headers） 
 Content-Type string （必选） 
 请求内容类型。必须设置为 application/json 。
 Authorization string （必选） 
 请求身份认证。使用阿里云百炼 API Key，格式为 Bearer <API Key> 。
 X-DashScope-Async string （必选） 
 异步处理配置。HTTP 请求只支持异步调用，必须设置为 enable 。
 重要 缺少此请求头将报错：“current user api does not support synchronous calls”。
 请求体（Request Body） 
 model string （必选） 
 模型名称。可选值：
 happywan ：标准版。
 happywan-prime ：优速版，任务完成速度更快，能力对齐标准版。
 happywan-prime-us ：优速版，任务完成速度更快，能力对齐标准版。
 input object （必选） 
 输入的基本信息。 prompt 和 media 必填其一。
 属性
 prompt string （条件必选）
 文本提示词，用来描述期望生成的视频内容。不超过 25000 个字符，每个汉字或字母占一个字符，超过部分会自动截断。
 支持中英文，与 media 必填其一。在全能参考模式下，可用“图 1”“视频 1”“音频 1”等指代 media 数组中对应顺序的媒体素材。
 提示词写作请参见 HappyWan 视频生成 Prompt 指南 。
 media array （条件必选）
 媒体素材数组，支持图像、视频和音频输入，与 prompt 必填其一。
 每个元素为一个媒体对象，包含 type 和 url 字段。
 参考生视频时，素材按数组顺序定义引用顺序，各类素材分别计数：
 第 1 个 reference_image 对应“图 1”，第 2 个对应“图 2”，以此类推。
 第 1 个 reference_video 对应“视频 1”，第 2 个对应“视频 2”，以此类推。
 第 1 个 reference_audio 对应“音频 1”，第 2 个对应“音频 2”，以此类推。
 属性
 type string （必选） 
 媒体素材类型。可选值：
 first_frame ：首帧图像。最多 1 张，严格作为视频第一帧。
 last_frame ：尾帧图像。最多 1 张，严格作为视频最后一帧。
 reference_image ：参考图像。最多 50 张。
 reference_video ：参考视频。最多 10 段，总时长不超过 45 秒。
 reference_audio ：参考音频。最多 10 段，总时长不超过 45 秒。
 重要 不同 type 的组合规则和限制请参见 素材组合 。
 url string （必选） 
 媒体素材 URL 或 Base64 编码数据。
 传入图像（type=first_frame / last_frame / reference_image）
 参考图像 URL 或 Base64 编码数据。
 图像限制：
 格式：JPEG、JPG、PNG（不建议传入透明图）、BMP、WEBP、HEIC、HEIF、TIFF、GIF。GIF 作为首尾帧图像时，仅取第一帧画面。
 分辨率：单边 [240, 8000] 像素。
 长宽比：不超过 8:1。
 文件大小：不超过 30 MB。大文件不要使用 Base64 编码。
 支持的输入格式：
 公网 URL：
 支持 HTTP 或 HTTPS 协议。
 示例值： https://xxx/xxx.png 。
 临时 URL：
 支持 OSS 协议，需先 上传文件获取临时 URL 。
 示例值： oss://dashscope-instant/xxx/xxx.png 。
 Base64 编码图像字符串：
 格式： data:{MIME_type};base64,{base64_data} 。
 示例值： data:image/png;base64,GDU7MtCZzEbTbmRZ...... （仅展示片段）。
 详情请参见 传入图像 。
 传入视频（type=reference_video）
 参考视频 URL。
 视频限制：
 格式：mp4、mov。
 mp4：视频编码为 H.264/AVC、H.265/HEVC；音频编码为 AAC、MP3。
 mov：视频编码为 H.264/AVC、H.265/HEVC；音频编码为 AAC、MP3、PCM。
 时长：单个 [2, 45] 秒，总时长不超过 45 秒。
 帧率：[24, 60] fps。支持可变帧率（VFR）视频，平均帧率需在 [24, 60] 范围内。
 分辨率：单边 [240, 4096] 像素。
 长宽比：不超过 8:1。
 单文件大小：不超过 200 MB。
 支持的输入格式：
 公网 URL：支持 HTTP 或 HTTPS 协议，示例值为 https://xxx/xxx.mp4 。
 临时 URL：支持 OSS 协议，需先 上传文件获取临时 URL ，示例值为 oss://dashscope-instant/xxx/xxx.mp4 。
 传入音频（type=reference_audio）
 参考音频 URL 或 Base64 编码数据。
 音频限制：
 格式：wav、mp3。
 时长：单个 [2, 45] 秒，总时长不超过 45 秒。
 单文件大小：不超过 15 MB。
 支持的输入格式：
 公网 URL：支持 HTTP 或 HTTPS 协议，示例值为 https://xxx/xxx.mp3 。
 临时 URL：支持 OSS 协议，需先 上传文件获取临时 URL ，示例值为 oss://dashscope-instant/xxx/xxx.mp3 。
 Base64 编码音频字符串：
 格式： data:{MIME_type};base64,{base64_data} 。
 示例值： data:audio/mp3;base64,GDU7MtCZzEbTbmRZ...... （仅展示片段）。
 parameters object （可选）
 视频处理参数。
 属性
 reference_task_type string （可选）
 视频生成的任务类型。默认值为 auto 。可选值：
 auto ：模型根据输入素材自动判定任务类型。
 reference ：参考生视频任务， ratio 和 duration 无特殊限制。
 edit ：视频编辑任务， ratio 必须为 adaptive ， duration 必须为 -1 。
 extend ：视频延长任务， ratio 必须为 adaptive ；输入素材仅限视频， media.type 必须为 reference_video 。
 说明 文生视频和图生视频任务的 reference_task_type 必须为 auto 。
 resolution string （可选）
 生成视频的分辨率档位。默认值为 1080P 。可选值：
 1080P 
 720P 
 480P 
 ratio string （可选）
 生成视频的宽高比。默认值为 adaptive 。可选值：
 adaptive ：根据输入媒体比例和意图自动推荐合适的宽高比。
 21:9 
 16:9 
 4:3 
 1:1 
 3:4 
 9:16 
 各档位的具体像素值请参见 视频宽高比与像素值 。
 说明 视频编辑和视频延长任务的 ratio 必须为 adaptive 。
 duration integer （可选）
 生成视频的时长，单位为秒。默认值为 -1 。传具体秒数时，取值范围为 [2, 45] 的整数。
 传 -1 时启用智能时长模式，模型根据 prompt 和媒体素材自动确定生成视频的时长，时长范围同样为 [2, 45] 秒。
 说明 
 视频编辑任务的 duration 必须为 -1 。输出时长可能为非整数秒，且可能略短于输入视频，误差约 0.2 秒。
 单向延长（向前或向后）时，输出为延长片段， duration 指定延长片段的时长；输入视频与输出的延长片段均计费。
 双向延长（同时向前向后）时，输出为完整片段， duration 指定“延长片段+输入视频片段”的总时长；输入视频与输出的完整片段均计费。
 audio boolean （可选）
 输出视频是否包含音频。默认值为 true 。可选值：
 true ：输出视频包含声音。
 false ：输出视频不包含音轨。
 开关声音价格相同。
 return_last_frame boolean （可选）
 是否返回生成视频的尾帧图像。默认值为 false 。可选值：
 true ：返回 JPEG 格式的尾帧图像，宽高像素值与生成视频一致，无水印。
 false ：不返回尾帧图像。
 output_format string （可选）
 输出视频的格式。默认值为 mp4 。可选值：
 mp4 
 mov 
 watermark boolean （可选）
 是否添加水印标识。默认值为 false 。可选值：
 true ：添加水印。
 false ：不添加水印。
 文生视频
 仅通过 prompt 生成视频，不传入媒体文件， reference_task_type 设为 auto 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "一只小猫在月光下的屋顶上奔跑，城市的霓虹灯在远处闪烁，电影级画质，流畅运镜。"
 },
 "parameters": {
 "reference_task_type": "auto",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": 5,
 "audio": true
 }
}'
 首帧生视频
 传入 first_frame 指定视频首帧， reference_task_type 设为 auto ， ratio 设为 adaptive 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "清晨太阳刚刚升起，南瓜地里一颗挂着露珠的小南瓜缓缓裂开，从裂缝中透出金光。",
 "media": [
 {
 "type": "first_frame",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260414/welyei/wan2.7-i2v-first-frame.webp"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "auto",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": 5,
 "audio": true
 }
}'
 尾帧生视频
 传入 last_frame 指定视频尾帧， reference_task_type 设为 auto ， ratio 设为 adaptive 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "南瓜裂开后，一只小兔子在南瓜中央出现，镜头缓缓推进。",
 "media": [
 {
 "type": "last_frame",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260414/zongha/wan2.7-i2v-last-frame.webp"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "auto",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": 5,
 "audio": true
 }
}'
 首尾帧生视频
 传入 first_frame 和 last_frame 指定首尾帧， reference_task_type 设为 auto ， ratio 设为 adaptive 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "清晨太阳刚刚升起，在南瓜地里面，有一颗小南瓜上面挂着露珠，突然小南瓜咔擦一声，出现了裂缝，从裂缝中透出金光，小南瓜伴随着金光裂开，出现一团白雾，一只小兔子在南瓜裂开的南瓜中央出现。",
 "media": [
 {
 "type": "first_frame",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260414/welyei/wan2.7-i2v-first-frame.webp"
 },
 {
 "type": "last_frame",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260414/zongha/wan2.7-i2v-last-frame.webp"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "auto",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": 5,
 "audio": true
 }
}'
 参考生视频
 组合参考图片和视频，通过素材编号描述生成意图， reference_task_type 设为 reference 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "视频 1 抱着图 3，在图 4 的椅子上弹奏一支舒缓的乡村民谣，并说道：\"今天的阳光真好。\"图 1 手中拿着图 2，路过视频 1，把手中的图 2 放到视频 1 旁边的桌子上，并说道：\"真好听，能不能再唱一遍\"。",
 "media": [
 {
 "type": "reference_image",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260408/sjuytr/wan-r2v-object-girl.jpg"
 },
 {
 "type": "reference_video",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260129/qigswt/wan-r2v-role2.mp4"
 },
 {
 "type": "reference_image",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260129/rtjeqf/wan-r2v-object3.png"
 },
 {
 "type": "reference_image",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260129/qpzxps/wan-r2v-object4.png"
 },
 {
 "type": "reference_image",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260129/wfjikw/wan-r2v-backgroud5.png"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "reference",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": 5,
 "audio": true
 }
}'
 视频编辑
 传入待编辑视频， reference_task_type 设为 edit ， ratio 设为 adaptive ， duration 设为 -1 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "将整个画面转换为黏土风格",
 "media": [
 {
 "type": "reference_video",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260402/ldnfdf/wan2.7-videoedit-style-change.mp4"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "edit",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": -1,
 "audio": true
 }
}'
 视频延长
 传入原始视频，通过提示词指定延长方向， reference_task_type 设为 extend ， ratio 设为 adaptive 。
 curl --location 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis' \
 -H 'X-DashScope-Async: enable' \
 -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
 -H 'Content-Type: application/json' \
 -d '{
 "model": "happywan-prime",
 "input": {
 "prompt": "将视频 1 向后延长，面包师端上刷好的面包，将刷子放到一旁，镜头跟随面包师，去斜后方的烤炉进行烤制",
 "media": [
 {
 "type": "reference_video",
 "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20260402/ldnfdf/wan2.7-videoedit-style-change.mp4"
 }
 ]
 },
 "parameters": {
 "reference_task_type": "extend",
 "resolution": "720P",
 "ratio": "adaptive",
 "duration": -1,
 "audio": true
 }
}'
 响应参数 
 output object 
 任务输出信息。
 属性
 task_id string 
 任务 ID，查询有效期为 24 小时。
 task_status string 
 任务状态。可选值：
 PENDING：任务排队中。
 RUNNING：任务处理中。
 SUCCEEDED：任务执行成功。
 FAILED：任务执行失败。
 CANCELED：任务已取消。
 UNKNOWN：任务不存在或状态未知。
 request_id string 
 请求唯一标识，用于请求明细溯源和问题排查。
 code string 
 请求失败的错误码，成功时不返回。详情请参见 错误码 。
 message string 
 请求失败的详细信息，成功时不返回。详情请参见 错误码 。
 成功响应
 创建成功后，保存 task_id 用于查询。
 {
 "output": {
 "task_status": "PENDING",
 "task_id": "0385dc79-5ff8-4d82-bcb6-xxxxxx"
 },
 "request_id": "4909100c-7b5a-9f92-bfe5-xxxxxx"
}
 异常响应
 创建任务失败时返回错误码和信息，请参见 错误码 进行排查。
 {
 "code": "InvalidApiKey",
 "message": "No API-key provided.",
 "request_id": "7438d53d-6eb8-4596-8835-xxxxxx"
}
 步骤 2：根据任务 ID 查询结果 
 北京
 GET https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 新加坡
 GET https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 日本（东京）
 GET https://{WorkspaceId}.ap-northeast-1.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 德国（法兰克福）
 GET https://{WorkspaceId}.eu-central-1.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 美国（弗吉尼亚）
 GET https://{WorkspaceId}.us-east-1.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 中国香港
 GET https://{WorkspaceId}.cn-hongkong.maas.aliyuncs.com/api/v1/tasks/{task_id} 
 说明 
 轮询建议 ：视频生成约需数分钟，可设置合理的查询间隔，如 15 秒。
 任务状态流转 ：PENDING（排队中）→ RUNNING（处理中）→ SUCCEEDED（成功）/ FAILED（失败）。
 结果链接 ：成功后返回视频链接，有效期为 24 小时，请及时下载并转存至永久存储，如 阿里云 OSS 。
 task_id 有效期 ：24 小时，超时后无法查询，接口返回 UNKNOWN 。
 RPS 限制 ：查询接口默认 RPS 为 20。如需更高频查询或事件通知，可 配置异步任务回调 。
 更多操作 ：批量查询、取消任务等请参见 管理异步任务 。
 请求参数 
 请求头（Headers） 
 Authorization string （必选） 
 请求身份认证。使用阿里云百炼 API Key，格式为 Bearer <API Key> 。
 URL 路径参数（Path parameters） 
 task_id string （必选） 
 任务 ID。
 查询任务结果
 将 {task_id} 替换为创建任务时返回的 task_id ，将 {WorkspaceId} 替换为真实的 业务空间 ID 。
 curl -X GET 'https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/api/v1/tasks/{task_id}' \
 --header "Authorization: Bearer $DASHSCOPE_API_KEY"
 响应参数 
 output object 
 任务输出信息。
 属性
 task_id string 
 任务 ID，查询有效期为 24 小时。
 task_status string 
 任务状态。可选值：
 PENDING：任务排队中。
 RUNNING：任务处理中。
 SUCCEEDED：任务执行成功。
 FAILED：任务执行失败。
 CANCELED：任务已取消。
 UNKNOWN：任务不存在或状态未知。
 submit_time string 
 任务提交时间，格式为 YYYY-MM-DD HH:mm:ss.SSS 。
 scheduled_time string 
 任务执行时间，格式为 YYYY-MM-DD HH:mm:ss.SSS 。
 end_time string 
 任务完成时间，格式为 YYYY-MM-DD HH:mm:ss.SSS 。
 orig_prompt string 
 原始输入的提示词。
 video_url string 
 生成视频的 URL，任务成功时返回。默认输出 MP4（H.264 编码）格式，设置 output_format=mov 时输出 MOV 格式。
 last_frame_url string 
 生成尾帧图像的 URL。设置 return_last_frame=true 且任务成功时返回，图像格式为 JPEG。
 output_format string 
 生成视频的格式，由入参指定，默认值为 mp4 。
 code string 
 请求失败的错误码，成功时不返回。详情请参见 错误码 。
 message string 
 请求失败的详细信息，成功时不返回。详情请参见 错误码 。
 usage object 
 输出信息统计，只对成功的结果计数。
 属性
 video_count integer 
 生成视频的数量，固定为 1。
 duration float 
 总视频时长，单位为秒。无输入参考视频时，等于输出视频时长；有输入参考视频时，等于输入视频时长与输出视频时长之和。
 input_video_duration float 
 输入视频时长，单位为秒。无视频输入时为 0.0 。
 output_video_duration float 
 输出视频时长，单位为秒。
 fps integer 
 生成视频的帧率，默认值为 24。
 SR integer 
 生成视频的分辨率。示例值：720。
 ratio string 
 生成视频的实际宽高比。 ratio 为 adaptive 或编辑、延长任务时，可能返回不属于入参枚举的比例（例如 1259:540 ）。示例值：16:9。
 model string 
 模型名称，与创建任务时传入的 model 一致。示例值： happywan-prime 。
 request_id string 
 请求唯一标识，用于请求明细溯源和问题排查。
 任务执行成功
 视频 URL 有效期为 24 小时，请及时保存。
 {
 "request_id": "78c9b768-0285-996c-b682-xxxxxx",
 "model": "happywan-prime",
 "output": {
 "task_id": "17ed7e50-00cf-4509-aea1-xxxxxx",
 "task_status": "SUCCEEDED",
 "submit_time": "2026-08-06 10:01:35.452",
 "scheduled_time": "2026-08-06 10:01:35.507",
 "end_time": "2026-08-06 10:13:33.838",
 "orig_prompt": "A golden retriever running on a sunny beach, waves crashing in the background, cinematic lighting",
 "video_url": "https://dashscope-result-bj.oss-cn-beijing.aliyuncs.com/xxx/video.mp4",
 "output_format": "mp4"
 },
 "usage": {
 "video_count": 1,
 "duration": 5.0,
 "input_video_duration": 0.0,
 "output_video_duration": 5.0,
 "fps": 24,
 "SR": 720,
 "ratio": "16:9"
 }
}
 任务执行失败
 task_status 为 FAILED 时返回错误码和信息，详情请参见 错误码 。
 {
 "request_id": "e5e57877-c0fc-47ed-8fad-xxxxxx",
 "output": {
 "task_id": "eff1443c-ccab-4676-aad3-xxxxxx",
 "task_status": "FAILED",
 "code": "InvalidParameter",
 "message": "The two modes are mutually exclusive. Do not pass reference_xx and first_frame/last_frame at the same time."
 }
}
 任务查询过期
 task_id 查询有效期为 24 小时，超时后返回 UNKNOWN 。
 {
 "request_id": "a4de7c32-7057-9f82-8581-xxxxxx",
 "output": {
 "task_id": "502a00b1-19d9-4839-a82f-xxxxxx",
 "task_status": "UNKNOWN"
 }
}
 素材组合 
 说明 仅支持以下素材组合，传入其他组合将报错。
 文生视频 ：仅传入 prompt ，不传入 media 。
 {
 "input": {
 "prompt": "xxx"
 }
}
 图生视频、参考生视频、视频编辑、视频延长 需通过 media 数组传入素材，每个元素指定 type 和 url 。
 first_frame / last_frame 与 reference_image / reference_video / reference_audio 互斥，不能在同一请求中混用。
 reference_image 、 reference_video 、 reference_audio 之间可自由组合。
 首帧生视频 {
 "media": [
 { "type": "first_frame", "url": "xxx" }
 ]
}
 尾帧生视频 {
 "media": [
 { "type": "last_frame", "url": "xxx" }
 ]
}
 首尾帧生视频 {
 "media": [
 { "type": "first_frame", "url": "xxx" },
 { "type": "last_frame", "url": "xxx" }
 ]
}
 参考生视频 // 仅参考图片
{
 "media": [
 { "type": "reference_image", "url": "xxx" }
 ]
}
// 仅参考视频
{
 "media": [
 { "type": "reference_video", "url": "xxx" }
 ]
}
// 仅参考音频
{
 "media": [
 { "type": "reference_audio", "url": "xxx" }
 ]
}
// 图片+视频
{
 "media": [
 { "type": "reference_image", "url": "xxx" },
 { "type": "reference_video", "url": "xxx" }
 ]
}
// 图片+音频
{
 "media": [
 { "type": "reference_image", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
// 视频+音频
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
// 图片+视频+音频
{
 "media": [
 { "type": "reference_image", "url": "xxx" },
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
 视频编辑 // 必须包含 reference_video，可与 reference_image/reference_audio 组合
// 提示词包含编辑意图
// 仅参考视频
{
 "media": [
 { "type": "reference_video", "url": "xxx" }
 ]
}
// 视频+图片
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_image", "url": "xxx" }
 ]
}
// 视频+音频
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
// 视频+图片+音频
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_image", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
 视频延长 // 必须包含 reference_video，可与 reference_image/reference_audio 组合
// 提示词包含延长意图
// 仅参考视频
{
 "media": [
 { "type": "reference_video", "url": "xxx" }
 ]
}
// 视频+图片
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_image", "url": "xxx" }
 ]
}
// 视频+音频
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
// 视频+图片+音频
{
 "media": [
 { "type": "reference_video", "url": "xxx" },
 { "type": "reference_image", "url": "xxx" },
 { "type": "reference_audio", "url": "xxx" }
 ]
}
 视频宽高比与像素值 
 分辨率 宽高比 宽高像素 
 480P 16:9 854×480 
 4:3 752×560 
 1:1 640×640 
 3:4 560×752 
 9:16 480×854 
 21:9 992×432 
 720P 16:9 1280×720 
 4:3 1112×834 
 1:1 960×960 
 3:4 834×1112 
 9:16 720×1280 
 21:9 1470×630 
 1080P 16:9 1920×1080 
 4:3 1664×1248 
 1:1 1440×1440 
 3:4 1248×1664 
 9:16 1080×1920 
 21:9 2206×946 
 错误码 
 调用失败时，接口会返回错误码 code 和错误信息 message 。具体错误及处理方法，请参见 错误码 。
```
