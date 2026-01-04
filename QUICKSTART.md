# Quick Start Guide

## Step 1: Setup Configuration

1. Copy the example config file:
   ```bash
   cp config.yaml.example config.yaml
   ```

2. Edit `config.yaml` and add your WeChat API credentials:
   ```yaml
   wechat:
     app_id: "your_app_id_here"
     app_secret: "your_app_secret_here"
     default_author: "Your Name"
   ```

## Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

## Step 3: Create Your Article Structure

### Option 1: Recommended Structure (Auto-detection)

1. Create an article file in the `articles/` folder:
   ```
   articles/my_article.md
   ```

2. Create a folder with the same name for images:
   ```
   articles/my_article/
   ```

3. Put your images in that folder:
   ```
   articles/my_article/
   ├── cover.jpg
   ├── image1.jpg
   └── image2.png
   ```

### Complete Example:

```
悦彤有佳/
├── articles/
│   ├── my_article.md           ← Your article file
│   └── my_article/             ← Images folder (same name)
│       ├── cover.jpg
│       └── image1.jpg
├── config.yaml
├── src/
└── templates/
```

## Step 4: Write Your Article

Edit `articles/my_article.md`:

```markdown
---
title: "我的文章标题"
author: "作者名"
template: "standard"
cover_image: "cover.jpg"
---

这是文章内容。

![图片描述](image1.jpg)
```

**Important:**
- The article file (`.md`) is just text - it references images by filename
- The actual image files must exist in the `my_article/` folder
- Reference images by filename only (e.g., `image1.jpg`)

## Step 5: Test (Dry Run)

Before publishing, test with dry-run:

```bash
python src/main.py articles/my_article.md --dry-run
```

This will:
- ✅ Validate your article
- ✅ Check all images are found
- ✅ Verify template requirements
- ❌ Won't actually upload or publish

## Step 6: Publish

When ready, publish to WeChat draft box:

```bash
python src/main.py articles/my_article.md
```

Or specify a template:

```bash
python src/main.py articles/my_article.md --template news
```

## Example Commands

```bash
# List available templates
python src/main.py --list-templates

# Publish with default template
python src/main.py articles/my_article.md

# Publish with specific template
python src/main.py articles/my_article.md --template news

# Specify images folder explicitly (if not using auto-detection)
python src/main.py articles/my_article.md --images ./articles/my_article

# Dry run (test without publishing)
python src/main.py articles/my_article.md --dry-run
```

## Where Files Go

**Articles:** Put in `articles/` folder
- `articles/my_article.md`
- `articles/another_article.md`

**Images:** Put in folder named after article
- `articles/my_article/` → images for `my_article.md`
- `articles/another_article/` → images for `another_article.md`

**Configuration:** In project root
- `config.yaml` (create from `config.yaml.example`)

**Templates:** Already in `templates/` folder
- Don't need to change these unless creating custom templates

