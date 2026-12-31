# LTX-2.5 本地部署 · 底层提示词体系与算法配置文档

> 用途：本文件作为「提示词增强 / 推理引擎」的底层规则说明书，可直接交给 GPT（或本地大模型）用于配置底层算法、参考图绑定、镜头语言自动推理、分风格正反提示词挂载与喂养规范。
>
> 目标模型：**LTX-2.5**
> 目标：输入简短需求 + 多张参考图 → 自动展开为规范电影语言提示词 → 按画风自动挂载正向 / 反向约束 → 稳定输出人物、场景、调度、质感一致的视频。

---

## 0. 总体链路（算法视角）

```
用户简短需求 + 参考图列表（角色 / 场景 / 道具分组）
        │
        ▼
[参考图解析器]  为每张参考图分配 @ref ID，生成参考声明头
        │
        ▼
[镜头语言推理器]  依据需求自动补全：景别 / 焦点 / 光影 / 调度 / 动作时序 / 氛围
        │
        ▼
[风格匹配器]  识别画风（真人写实 / 3D 渲染 / 其他），挂载对应正向词 + 反向词 + 通用兜底反向词
        │
        ▼
[提示词组装器]  拼接：参考头 + 一致性约束 + 电影规范 + 主体段落 + 风格正向 + 风格反向 + 通用反向
        │
        ▼
送入 LTX-2.5（搭配 IC-LoRA / MSR 参考控制）→ 视频输出
```

**核心原则**
1. 参考一致性由 **IC-LoRA / MSR** 控制，提示词仅做辅助约束，不依赖文字强行锁脸。
2. 提示词使用流畅自然段落，不堆砌超长逗号标签；动作描述用现在进行时、按时序展开。
3. 一条镜头内不写冲突的相机指令（如同时推镜 + 环绕 + 剧烈抖动）。
4. 单段时长优先 3～6 秒；长视频分段生成后剪辑拼接，保证一致性。

---

## 1. 多参考图绑定规范（@ref 元数据）

### 1.1 参考分组规则
- 角色、场景、道具**分组**，避免角色与背景互相污染。
- 角色参考图优先白底、干净背景；含复杂背景的参考图容易把旧背景带入新场景。
- 角色参考图建议包含：正面特写、侧脸、全身；场景参考图包含：环境全貌、光影、色调、材质。

### 1.2 参考 ID 分配格式
```
@ref1：角色A｜参考图：正面特写、侧脸、全身，白底，固定五官服饰，无多余杂物
@ref2：角色B｜参考图：同上
@ref3：场景S1｜参考图：环境、建筑、光影、色调，干净无无关人物
@ref4：道具P1｜参考图：道具固定形态、材质
```

### 1.3 指代一致性约束
- 提示词内**全程复用同一个 @ref ID**，防止换脸、换场景漂移。
- 例：`@ref1 人物`、`@ref3 场景`，在所有镜头中保持 ID 不变。

### 1.4 图生视频模式约束
- **I2V（首帧图生视频）**：首帧仅锁定初始画面，提示词重点描述**后续动作与镜头运动**，不重复静态外观。
- **FLF2V（首末帧插值）**：描述中间状态变化与过渡。
- **多镜头**：单段控制在 2～4 个镜头；转场用 `hard cut to` / `dissolve to`；每次切镜重新声明景别、焦点、光影。

### 1.5 参考强度参数
- IC-LoRA / MSR 参考控制强度：**0.6～0.9**。
- 强度越高锁形象越强，过高会卡死动作；从 0.6 起步测试逐步上调。

### 1.6 前置固定头（每次生成自动拼接）
```
Reference Sheet Definition:
@ref1: [角色描述，匹配参考图：年龄、五官、发型、服装、标志性特征]
@ref2: [角色描述]
@ref3: [场景描述：环境、时间、色调、材质、空间结构]
Consistency rule: keep @ref1 character facial features, body shape, clothing unchanged in all shots; keep @ref3 scene structure, lighting palette consistent.
Cinematography rule: infer shot scale, camera movement, lighting direction, depth of field, focus point, motion continuity; smooth natural motion, no sudden deformation, no identity swap.
```

---

## 2. 镜头语言自动推理词典（喂养给推理模型）

推理器接收简短需求后，按以下六块自动补全：**景别 → 场景光影 → 主体动作 → 相机调度 → 质感风格 → 音频**。

### 2.1 景别映射
| 中文 | 英文标签 |
|---|---|
| 特写 | close-up |
| 中近景 | medium close-up |
| 中景 | medium shot |
| 全景 | wide shot |
| 大远景 | extreme wide shot |

### 2.2 相机调度映射
| 中文 | 英文标签 |
|---|---|
| 固定机位 | static shot |
| 缓慢推镜 | slow push in |
| 拉镜 | pull back |
| 左 / 右横移 | pan left / pan right |
| 跟拍 | tracking shot |
| 手持呼吸感 | handheld |
| 环绕运镜 | orbit |
| 低角度 | low angle |
| 高角度 | high angle |

### 2.3 光影色调映射
| 中文 | 英文标签 |
|---|---|
| 主光 | key light |
| 轮廓光 | rim light |
| 柔光补光 | soft fill |
| 硬光阴影 | hard shadow |
| 黄金时刻 | golden hour |
| 阴天漫射光 | overcast diffuse light |
| 冷青调 | cool cyan tone |
| 黄昏粉紫调 | dusk pink-purple tone |
| 胶片颗粒 | film grain |

### 2.4 动作规范
- 现在进行时，按时序描述：先发生什么、再发生什么。
- 优先小幅自然动作；避免极端扭曲、超出人体结构的动作。
- 对白放入英文引号内；不需要音频时明确写 `no speech, quiet ambient only`。

### 2.5 标准展开模板（推理器自动填充）
```
{景别}, focus on {焦点位置}, {@ref角色} in {@ref场景}, {时序动作描述}, {光影+色调}, {相机运动方式}, {质感画风}, {环境氛围}, sound: {环境音 / 对白}
```

---

## 3. 分风格正向 / 反向提示词库（自动挂载）

### 3.1 真人写实画风（实拍、电影人像、纪录片）

**✅ 正向追加词**
```
photorealistic, real human skin texture, natural skin pores, subtle skin subsurface scattering, natural eye reflection, natural hair strands, soft natural lighting, 35mm film shot, slight film grain, shallow depth of field, natural human motion, realistic cloth fold, natural body physics, correct human anatomy, realistic color grading, HDR, natural dynamic range
```

**❌ 反向追加词**
```
cartoon, anime, 3d render, plastic skin, porcelain skin, over-smoothing, airbrushed, doll, deformed face, distorted limbs, extra fingers, missing fingers, mutated, cross-eye, distorted eye, face swap, flickering face, morphing identity, watermark, text, logo, subtitle, ugly, blurry, overexposed, underexposed, jitter, glitch, weird facial expression, unnatural stiff pose, uncanny valley, stylized painting
```

**注意要点**
- 人脸特写保证主光打向面部，光线方向稳定。
- 禁止同时混入油画、二次元、卡通风格标签。
- 单段时长 3～6 秒，长视频分段拼接。

### 3.2 3D 渲染画风（Blender / UE5 / PBR 写实 3D）

**✅ 正向追加词**
```
3D render, octane render, unreal engine 5, physically based rendering, PBR material, clear surface roughness, subsurface scattering, soft ray tracing, global illumination, clean render, cinematic lighting, depth of field, sharp material details, mesh consistent, rigged character motion, smooth animation, clean ambient occlusion
```

**❌ 反向追加词**
```
photorealistic photo, raw camera footage, film grain, real skin, 2d cartoon, anime, sketch, painting, deformed mesh, broken topology, floating geometry, texture flicker, distorted face, face morph, extra limbs, jitter, glitch, watermark, text, logo, uncanny plastic artifact, messy noise, inconsistent shader
```

**注意要点**
- 统一渲染风格，不同时堆砌多个渲染器标签。
- 重点约束材质一致性，防止一段变金属、一段变黏土。
- 约束骨骼动作，避免关节扭曲。
- 风格化卡通 3D 额外加 `Pixar style, stylized character`，不混入真人皮肤描述。

### 3.3 通用兜底反向词（所有风格常驻）
```
flicker, frame jump, unstable motion, artifact, noise, compression artifact, text, signature, watermark, logo, subtitle, duplicate subject, extra person, inconsistent perspective, morphing, shape warp, blurry, low resolution
```

### 3.4 风格匹配规则（供算法实现）
1. 识别需求关键词：真人 / 实拍 / 电影 / 皮肤 / 纪录片 → 走 3.1；3D / 渲染 / 引擎 / PBR / 模型 → 走 3.2。
2. 风格冲突时，以用户明确指定的画风为准；未指定时默认真人写实。
3. 反向词 = 对应风格反向词 + 通用兜底反向词；不跨风格混入对方反向词。

---

## 4. 数据集喂养规范（微调 / 提示词增强训练）

### 4.1 样本格式
```
用户简短输入 + 参考表描述 + 标准展开提示词 + 风格标签（real / 3d）
```

### 4.2 样本多样性要求
- 景别：特写、中近景、中景、全景、大远景。
- 调度：固定机位、推镜、拉镜、横移、跟拍、手持、环绕、俯仰角。
- 场景：室内 / 室外、晨 / 昏 / 夜、不同光影色调。
- 镜头：单镜头、多镜头切换、转场。

### 4.3 负样本规范
- 绑定崩坏视频对应的坏提示词，教模型识别：跳脸、变形、闪烁、材质漂移、多余肢体、乱码水印。

### 4.4 喂养禁忌
- 不一次性喂超长提示词；LTX-2.5 偏好流畅自然段落。
- 不同时写入冲突相机指令。
- 负样本与正样本配比均衡，避免模型过度保守、动作僵硬。

---

## 5. 稳定生成参数基准

| 参数 | 推荐范围 | 说明 |
|---|---|---|
| CFG | 3.0 ～ 3.5 | 过高易动作僵硬、画面崩坏 |
| 采样步数 | 跟随蒸馏版本（8 / 16 步按需测试） | 按所用蒸馏版本调整 |
| 参考控制强度 | 0.6 ～ 0.9 | IC-LoRA / MSR，起步 0.6 |
| 单段时长 | 3 ～ 6 秒 | 长视频分段生成后拼接 |

---

## 6. 完整示例（端到端）

### 6.1 用户输入
> 需求：@ref1 少女缓慢转头看向镜头，黄昏，安静，手持呼吸感，真人电影感
> @ref1：黑色短发少女，水手服；@ref3：黄昏海边，粉紫黄昏天空

### 6.2 自动展开完整提示词
```
Reference Sheet Definition:
@ref1: young girl, short black hair, sailor uniform, consistent facial features
@ref3: seaside at dusk, pink-purple sunset sky, sea surface, soft evening ambient light
Consistency rule: keep @ref1 character facial features, body shape, clothing unchanged in all shots; keep @ref3 scene structure, lighting palette consistent.
Cinematography rule: infer shot scale, camera movement, lighting direction, depth of field, focus point, motion continuity; smooth natural motion, no sudden deformation, no identity swap.
Medium close-up, focus on the girl's face, @ref1 girl stands in @ref3 seaside dusk, slowly turns her head toward camera, gentle breath movement of hair, soft rim light from sunset, handheld slight breathing motion, 35mm film shot, subtle film grain, shallow depth of field, natural skin texture, realistic color grading, sound: soft sea breeze, quiet wave sound
```

### 6.3 自动追加
- 正向：真人写实正向词（3.1）
- 反向：真人写实反向词（3.1）+ 通用兜底反向词（3.3）

---

## 7. 避坑清单

1. LTX-2.5 原生锁脸能力弱，一致性依靠 IC-LoRA / MSR，提示词仅辅助约束，不能单靠文字杜绝跳脸。
2. 角色参考图优先白底分离；复杂背景参考图易污染新场景。
3. 关闭官方 Prompt Enhancer 时，完全使用本套本地推理增强输出，控制权在本地脚本。
4. 不需要音频时明确写 `no speech, quiet ambient only`。
5. 多镜头长片必须分段生成，再做剪辑衔接；相邻段以尾帧作为下一段首帧参考，防止变脸漂移。

---

## 8. 算法落地检查清单（交给 GPT 配置时逐项确认）

- [ ] 参考图解析器能为每张图分配稳定 @ref ID，并生成参考声明头。
- [ ] 镜头推理器能从简短需求补全景别 / 焦点 / 光影 / 调度 / 动作 / 音频。
- [ ] 风格匹配器能区分真人写实 / 3D 渲染，并正确挂载正反词。
- [ ] 反向词 = 风格反向 + 通用兜底，无跨风格误挂。
- [ ] 提示词组装顺序：参考头 → 一致性约束 → 电影规范 → 主体段落 → 风格正向 → 风格反向 → 通用反向。
- [ ] 参数默认值：CFG 3.0～3.5、参考强度 0.6～0.9、单段 3～6 秒。
- [ ] 负样本覆盖跳脸、变形、闪烁、材质漂移、多余肢体、乱码水印。

> （注：部分内容由豆包 AI 生成）