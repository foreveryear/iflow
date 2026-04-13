const pptxgen = require('pptxgenjs');
const sharp = require('sharp');
const fs = require('fs');
const path = require('path');

const workDir = 'C:\\Users\\86175\\Desktop\\iflow\\ecommerce_review_mining\\docs\\ppt_workspace';

// 配色方案
const colors = {
  primary: '1A365D',      // 深蓝
  secondary: '2C5282',    // 中蓝
  accent: 'ED8936',       // 橙色
  bgLight: 'F7FAFC',      // 浅灰背景
  text: '2D3748',         // 深灰文字
  white: 'FFFFFF'
};

// 创建渐变背景
async function createGradientBg(filename, color1, color2) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="810">
    <defs>
      <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" style="stop-color:#${color1}"/>
        <stop offset="100%" style="stop-color:#${color2}"/>
      </linearGradient>
    </defs>
    <rect width="100%" height="100%" fill="url(#g)"/>
  </svg>`;
  await sharp(Buffer.from(svg)).png().toFile(path.join(workDir, filename));
}

// 创建装饰图形
async function createDecoShape(filename, color) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">
    <circle cx="100" cy="100" r="80" fill="#${color}" opacity="0.3"/>
  </svg>`;
  await sharp(Buffer.from(svg)).png().toFile(path.join(workDir, filename));
}

// 创建所有HTML幻灯片
function createSlideHTML(slideNum, content) {
  const htmlPath = path.join(workDir, `slide${slideNum}.html`);
  fs.writeFileSync(htmlPath, content);
  return htmlPath;
}

async function main() {
  console.log('Creating gradient backgrounds...');
  
  // 创建背景图片
  await createGradientBg('bg-cover.png', '1A365D', '2C5282');
  await createGradientBg('bg-content.png', 'F7FAFC', 'EDF2F7');
  await createDecoShape('deco-circle.png', 'ED8936');

  console.log('Creating presentation...');
  
  const pptx = new pptxgen();
  pptx.layout = 'LAYOUT_16x9';
  pptx.author = '毕业生';
  pptx.title = '基于自然语言处理技术的电商评论挖掘系统 - 开题报告';

  // ========== 幻灯片1: 封面 ==========
  const slide1 = pptx.addSlide();
  slide1.addImage({ path: path.join(workDir, 'bg-cover.png'), x: 0, y: 0, w: 10, h: 5.625 });
  
  // 装饰线条
  slide1.addShape(pptx.shapes.RECTANGLE, { x: 0.8, y: 1.5, w: 0.08, h: 2.5, fill: { color: 'ED8936' } });
  
  slide1.addText('基于自然语言处理技术的\n电商评论挖掘系统', {
    x: 1.1, y: 1.5, w: 7.5, h: 1.8,
    fontSize: 36, bold: true, color: 'FFFFFF', fontFace: 'Arial',
    lineSpacing: 50
  });
  
  slide1.addText('—— 开题报告 ——', {
    x: 1.1, y: 3.3, w: 4, h: 0.5,
    fontSize: 20, color: 'ED8936', fontFace: 'Arial'
  });
  
  slide1.addText('指导教师：XXX 教授\n答辩学生：XXX\n学号：XXXXXXXXXX\n专业：计算机科学与技术', {
    x: 1.1, y: 4.0, w: 4, h: 1.2,
    fontSize: 14, color: 'E2E8F0', fontFace: 'Arial', lineSpacing: 24
  });
  
  slide1.addText('2026年3月', {
    x: 7.5, y: 5.0, w: 2, h: 0.3,
    fontSize: 12, color: 'E2E8F0', fontFace: 'Arial', align: 'right'
  });

  // ========== 幻灯片2: 目录 ==========
  const slide2 = pptx.addSlide();
  slide2.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  
  // 左侧装饰条
  slide2.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide2.addText('目 录', {
    x: 0.5, y: 0.4, w: 2, h: 0.6,
    fontSize: 28, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  
  slide2.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.95, w: 1.5, h: 0.06, fill: { color: 'ED8936' } });
  
  const tocItems = [
    '01  研究背景与意义',
    '02  国内外研究现状',
    '03  研究内容与目标',
    '04  技术方案与系统架构',
    '05  进度安排与预期成果',
    '06  参考文献'
  ];
  
  tocItems.forEach((item, i) => {
    slide2.addText(item, {
      x: 0.8, y: 1.4 + i * 0.65, w: 8, h: 0.55,
      fontSize: 18, color: '2D3748', fontFace: 'Arial'
    });
    slide2.addShape(pptx.shapes.RECTANGLE, { 
      x: 0.5, y: 1.85 + i * 0.65, w: 8, h: 0.01, 
      fill: { color: 'E2E8F0' } 
    });
  });

  // ========== 幻灯片3: 研究背景 ==========
  const slide3 = pptx.addSlide();
  slide3.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide3.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide3.addText('01  研究背景', {
    x: 0.5, y: 0.4, w: 4, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide3.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 内容卡片
  slide3.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 1.3, w: 4.3, h: 1.8, 
    fill: { color: 'FFFFFF' }, 
    shadow: { type: 'outer', blur: 3, offset: 2, angle: 45, opacity: 0.15 },
    rectRadius: 0.1
  });
  
  slide3.addText('电商行业蓬勃发展', {
    x: 0.7, y: 1.45, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  
  slide3.addText('• 中国网络购物用户规模超8亿\n• 年交易额突破15万亿元\n• 用户评论成为购买决策重要参考', {
    x: 0.7, y: 1.9, w: 4, h: 1.0,
    fontSize: 13, color: '4A5568', fontFace: 'Arial', lineSpacing: 20
  });
  
  // 第二个卡片
  slide3.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 5.1, y: 1.3, w: 4.3, h: 1.8, 
    fill: { color: 'FFFFFF' }, 
    shadow: { type: 'outer', blur: 3, offset: 2, angle: 45, opacity: 0.15 },
    rectRadius: 0.1
  });
  
  slide3.addText('评论数据价值巨大', {
    x: 5.3, y: 1.45, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  
  slide3.addText('• 消费者：获取真实产品反馈\n• 商家：改进产品与服务\n• 平台：优化推荐与监管', {
    x: 5.3, y: 1.9, w: 4, h: 1.0,
    fontSize: 13, color: '4A5568', fontFace: 'Arial', lineSpacing: 20
  });
  
  // 第三个卡片
  slide3.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 3.3, w: 8.9, h: 1.5, 
    fill: { color: 'EBF8FF' }, 
    line: { color: '2C5282', width: 1 },
    rectRadius: 0.1
  });
  
  slide3.addText('现实挑战', {
    x: 0.7, y: 3.45, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: '2C5282', fontFace: 'Arial'
  });
  
  slide3.addText('• 海量评论人工分析成本高、效率低\n• 评论质量参差不齐，存在虚假评论\n• 缺乏有效的自动化分析工具', {
    x: 0.7, y: 3.9, w: 8.5, h: 0.8,
    fontSize: 13, color: '4A5568', fontFace: 'Arial', lineSpacing: 20
  });

  // ========== 幻灯片4: 研究意义 ==========
  const slide4 = pptx.addSlide();
  slide4.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide4.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide4.addText('01  研究意义', {
    x: 0.5, y: 0.4, w: 4, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide4.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 理论意义
  slide4.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 1.3, w: 4.3, h: 3.2, 
    fill: { color: '1A365D' },
    rectRadius: 0.1
  });
  
  slide4.addText('理论意义', {
    x: 0.7, y: 1.5, w: 4, h: 0.5,
    fontSize: 18, bold: true, color: 'FFFFFF', fontFace: 'Arial'
  });
  
  slide4.addText('• 探索NLP技术在电商评论领域的应用模式\n\n• 研究中文评论情感分析的优化方法\n\n• 构建电商评论主题挖掘的理论框架\n\n• 为相关领域研究提供参考案例', {
    x: 0.7, y: 2.1, w: 4, h: 2.2,
    fontSize: 13, color: 'E2E8F0', fontFace: 'Arial', lineSpacing: 22
  });
  
  // 实践意义
  slide4.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 5.1, y: 1.3, w: 4.3, h: 3.2, 
    fill: { color: 'ED8936' },
    rectRadius: 0.1
  });
  
  slide4.addText('实践意义', {
    x: 5.3, y: 1.5, w: 4, h: 0.5,
    fontSize: 18, bold: true, color: 'FFFFFF', fontFace: 'Arial'
  });
  
  slide4.addText('• 为消费者提供智能决策支持\n\n• 帮助商家精准定位产品问题\n\n• 提升电商平台的用户体验\n\n• 推动电商行业数据化运营', {
    x: 5.3, y: 2.1, w: 4, h: 2.2,
    fontSize: 13, color: 'FFFFFF', fontFace: 'Arial', lineSpacing: 22
  });

  // ========== 幻灯片5: 国内外研究现状 ==========
  const slide5 = pptx.addSlide();
  slide5.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide5.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide5.addText('02  国内外研究现状', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide5.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 国外研究
  slide5.addText('国外研究', {
    x: 0.5, y: 1.3, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  slide5.addText('• Pang & Lee (2008): 情感分析基础理论与方法体系\n• Liu (2012): 情感词典构建与观点挖掘技术\n• Socher et al. (2013): 递归神经网络情感分类\n• Devlin et al. (2019): BERT预训练模型在NLP中的应用', {
    x: 0.5, y: 1.75, w: 9, h: 1.1,
    fontSize: 13, color: '4A5568', fontFace: 'Arial', lineSpacing: 20
  });
  
  slide5.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 2.9, w: 9, h: 0.01, fill: { color: 'E2E8F0' } });
  
  // 国内研究
  slide5.addText('国内研究', {
    x: 0.5, y: 3.1, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  slide5.addText('• 清华大学: 中文情感词典构建与细粒度情感分析\n• 中科院: 面向电商评论的情感计算方法研究\n• 阿里巴巴: 商品评论挖掘与智能推荐系统\n• 百度: 基于深度学习的情感分析平台', {
    x: 0.5, y: 3.55, w: 9, h: 1.1,
    fontSize: 13, color: '4A5568', fontFace: 'Arial', lineSpacing: 20
  });
  
  slide5.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 4.7, w: 9, h: 0.01, fill: { color: 'E2E8F0' } });
  
  // 研究空白
  slide5.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 4.85, w: 8.9, h: 0.6, 
    fill: { color: 'FEF3C7' }, 
    line: { color: 'ED8936', width: 1 },
    rectRadius: 0.05
  });
  
  slide5.addText('研究空白：针对中文电商评论的轻量级、易部署的情感分析与主题挖掘系统研究较少', {
    x: 0.7, y: 4.95, w: 8.5, h: 0.4,
    fontSize: 12, color: '92400E', fontFace: 'Arial'
  });

  // ========== 幻灯片6: 研究内容 ==========
  const slide6 = pptx.addSlide();
  slide6.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide6.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide6.addText('03  研究内容与目标', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide6.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 研究目标
  slide6.addText('研究目标', {
    x: 0.5, y: 1.2, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  slide6.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 1.6, w: 8.9, h: 0.8, 
    fill: { color: 'EBF8FF' },
    rectRadius: 0.05
  });
  
  slide6.addText('构建一个基于自然语言处理技术的电商评论挖掘系统，实现评论数据的自动化采集、情感分析、主题挖掘与可视化展示。', {
    x: 0.7, y: 1.7, w: 8.5, h: 0.6,
    fontSize: 14, color: '2C5282', fontFace: 'Arial'
  });
  
  // 主要研究内容
  slide6.addText('主要研究内容', {
    x: 0.5, y: 2.6, w: 4, h: 0.4,
    fontSize: 16, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  const contents = [
    { num: '01', title: '数据采集与管理', desc: '电商评论数据的批量导入、存储与查询' },
    { num: '02', title: '文本预处理', desc: '中文分词、停用词过滤、文本向量化' },
    { num: '03', title: '情感分析', desc: '基于机器学习的情感极性分类' },
    { num: '04', title: '主题挖掘', desc: 'LDA模型提取评论主题与关键词' },
    { num: '05', title: '可视化展示', desc: '情感分布、词云、趋势图表展示' }
  ];
  
  contents.forEach((item, i) => {
    const yPos = 3.0 + i * 0.5;
    slide6.addShape(pptx.shapes.OVAL, { 
      x: 0.5, y: yPos, w: 0.35, h: 0.35, 
      fill: { color: i < 2 ? 'ED8936' : 'E2E8F0' } 
    });
    slide6.addText(item.num, {
      x: 0.5, y: yPos + 0.05, w: 0.35, h: 0.25,
      fontSize: 9, bold: true, color: i < 2 ? 'FFFFFF' : '718096', fontFace: 'Arial', align: 'center'
    });
    slide6.addText(item.title, {
      x: 1.0, y: yPos + 0.05, w: 2.5, h: 0.3,
      fontSize: 13, bold: true, color: '2D3748', fontFace: 'Arial'
    });
    slide6.addText(item.desc, {
      x: 3.5, y: yPos + 0.05, w: 5.5, h: 0.3,
      fontSize: 12, color: '718096', fontFace: 'Arial'
    });
  });
  
  // 已完成标注
  slide6.addText('● 已完成核心功能', {
    x: 7.5, y: 3.0, w: 2, h: 0.3,
    fontSize: 10, color: 'ED8936', fontFace: 'Arial'
  });

  // ========== 幻灯片7: 技术方案 ==========
  const slide7 = pptx.addSlide();
  slide7.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide7.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide7.addText('04  技术方案', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide7.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 技术栈表格
  const techData = [
    [
      { text: '层级', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } },
      { text: '技术选型', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } },
      { text: '说明', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } }
    ],
    ['前端', 'HTML5 + CSS3 + JavaScript + ECharts', '响应式界面设计与数据可视化'],
    ['后端框架', 'Flask 2.x', '轻量级Python Web框架'],
    ['数据库', 'MySQL 8.0', '评论数据与用户信息存储'],
    ['中文分词', 'Jieba 0.42+', '高效中文分词工具'],
    ['机器学习', 'Scikit-learn', '情感分类模型训练'],
    ['主题模型', 'Gensim', 'LDA主题提取']
  ];
  
  slide7.addTable(techData, {
    x: 0.5, y: 1.2, w: 9, h: 3.5,
    colW: [1.5, 3.5, 4],
    border: { pt: 0.5, color: 'E2E8F0' },
    fontFace: 'Arial',
    fontSize: 12,
    align: 'center',
    valign: 'middle'
  });

  // ========== 幻灯片8: 系统架构 ==========
  const slide8 = pptx.addSlide();
  slide8.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide8.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide8.addText('04  系统架构', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide8.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 架构图 - 三层架构
  // 表示层
  slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.8, y: 1.3, w: 8.4, h: 0.9, 
    fill: { color: 'E6FFFA' },
    line: { color: '38B2AC', width: 2 },
    rectRadius: 0.1
  });
  slide8.addText('表示层（前端）', {
    x: 0.9, y: 1.35, w: 2, h: 0.35,
    fontSize: 12, bold: true, color: '234E52', fontFace: 'Arial'
  });
  slide8.addText('HTML + CSS + JavaScript + ECharts', {
    x: 0.9, y: 1.7, w: 8, h: 0.35,
    fontSize: 11, color: '4A5568', fontFace: 'Arial'
  });
  
  // 箭头
  slide8.addText('↕ HTTP/HTTPS', {
    x: 4, y: 2.25, w: 2, h: 0.3,
    fontSize: 10, color: '718096', fontFace: 'Arial', align: 'center'
  });
  
  // 业务逻辑层
  slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.8, y: 2.55, w: 8.4, h: 1.3, 
    fill: { color: 'EBF8FF' },
    line: { color: '3182CE', width: 2 },
    rectRadius: 0.1
  });
  slide8.addText('业务逻辑层（后端）', {
    x: 0.9, y: 2.6, w: 3, h: 0.35,
    fontSize: 12, bold: true, color: '2C5282', fontFace: 'Arial'
  });
  
  // 模块标签
  const modules = ['用户管理', '数据预处理', '情感分析', '主题挖掘', '可视化'];
  modules.forEach((mod, i) => {
    slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
      x: 1.0 + i * 1.65, y: 3.0, w: 1.5, h: 0.55, 
      fill: { color: 'FFFFFF' },
      line: { color: '3182CE', width: 1 },
      rectRadius: 0.05
    });
    slide8.addText(mod, {
      x: 1.0 + i * 1.65, y: 3.1, w: 1.5, h: 0.35,
      fontSize: 10, color: '2C5282', fontFace: 'Arial', align: 'center'
    });
  });
  
  // 箭头
  slide8.addText('↕ SQLAlchemy', {
    x: 4, y: 3.9, w: 2, h: 0.3,
    fontSize: 10, color: '718096', fontFace: 'Arial', align: 'center'
  });
  
  // 数据层
  slide8.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.8, y: 4.2, w: 8.4, h: 0.9, 
    fill: { color: 'FED7E2' },
    line: { color: 'D53F8C', width: 2 },
    rectRadius: 0.1
  });
  slide8.addText('数据层（数据库）', {
    x: 0.9, y: 4.25, w: 2, h: 0.35,
    fontSize: 12, bold: true, color: '702459', fontFace: 'Arial'
  });
  slide8.addText('MySQL 8.0', {
    x: 0.9, y: 4.6, w: 8, h: 0.35,
    fontSize: 11, color: '4A5568', fontFace: 'Arial'
  });

  // ========== 幻灯片9: 核心功能-情感分析 ==========
  const slide9 = pptx.addSlide();
  slide9.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide9.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  // 已完成标记
  slide9.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 8.5, y: 0.3, w: 1, h: 0.35, 
    fill: { color: '48BB78' },
    rectRadius: 0.05
  });
  slide9.addText('已完成', {
    x: 8.5, y: 0.35, w: 1, h: 0.25,
    fontSize: 10, bold: true, color: 'FFFFFF', fontFace: 'Arial', align: 'center'
  });
  
  slide9.addText('核心功能展示：情感分析模块', {
    x: 0.5, y: 0.4, w: 8, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide9.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 功能说明
  slide9.addText('功能描述', {
    x: 0.5, y: 1.2, w: 4, h: 0.35,
    fontSize: 14, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  slide9.addText('• 使用TF-IDF进行文本特征提取\n• 基于朴素贝叶斯/逻辑回归进行情感分类\n• 输出情感极性（正面/负面/中性）及置信度\n• 支持批量分析与统计', {
    x: 0.5, y: 1.55, w: 4.5, h: 1.3,
    fontSize: 12, color: '4A5568', fontFace: 'Arial', lineSpacing: 18
  });
  
  // 技术流程
  slide9.addText('技术流程', {
    x: 5.2, y: 1.2, w: 4, h: 0.35,
    fontSize: 14, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  // 流程图
  const flowSteps = ['原始评论', '文本清洗', '中文分词', 'TF-IDF', '分类模型', '情感标签'];
  flowSteps.forEach((step, i) => {
    slide9.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
      x: 5.2 + (i % 3) * 1.5, y: 1.6 + Math.floor(i / 3) * 0.7, w: 1.3, h: 0.45, 
      fill: { color: i === 4 ? 'ED8936' : 'FFFFFF' },
      line: { color: '2C5282', width: 1 },
      rectRadius: 0.05
    });
    slide9.addText(step, {
      x: 5.2 + (i % 3) * 1.5, y: 1.65 + Math.floor(i / 3) * 0.7, w: 1.3, h: 0.35,
      fontSize: 9, color: i === 4 ? 'FFFFFF' : '2C5282', fontFace: 'Arial', align: 'center'
    });
    if (i < 2) {
      slide9.addText('→', {
        x: 6.5 + (i % 3) * 1.5, y: 1.7 + Math.floor(i / 3) * 0.7, w: 0.2, h: 0.3,
        fontSize: 10, color: '718096', fontFace: 'Arial'
      });
    }
  });
  
  // 示例展示
  slide9.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 3.0, w: 8.9, h: 2.2, 
    fill: { color: 'FFFFFF' },
    shadow: { type: 'outer', blur: 3, offset: 2, angle: 45, opacity: 0.1 },
    rectRadius: 0.1
  });
  
  slide9.addText('分析示例', {
    x: 0.7, y: 3.1, w: 2, h: 0.35,
    fontSize: 12, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  
  // 示例表格
  const exampleData = [
    [
      { text: '评论内容', options: { fill: { color: '2C5282' }, color: 'FFFFFF', bold: true } },
      { text: '情感极性', options: { fill: { color: '2C5282' }, color: 'FFFFFF', bold: true } },
      { text: '置信度', options: { fill: { color: '2C5282' }, color: 'FFFFFF', bold: true } }
    ],
    ['"质量很好，物流很快，非常满意！"', { text: '正面', options: { color: '38A169' } }, '0.92'],
    ['"一般般吧，没有想象中那么好"', { text: '中性', options: { color: 'D69E2E' } }, '0.78'],
    ['"质量太差了，退货了，差评！"', { text: '负面', options: { color: 'E53E3E' } }, '0.95']
  ];
  
  slide9.addTable(exampleData, {
    x: 0.7, y: 3.5, w: 8.5, h: 1.5,
    colW: [5.5, 1.5, 1.5],
    border: { pt: 0.5, color: 'E2E8F0' },
    fontFace: 'Arial',
    fontSize: 11,
    align: 'center',
    valign: 'middle'
  });

  // ========== 幻灯片10: 核心功能-数据可视化 ==========
  const slide10 = pptx.addSlide();
  slide10.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide10.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  // 已完成标记
  slide10.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 8.5, y: 0.3, w: 1, h: 0.35, 
    fill: { color: '48BB78' },
    rectRadius: 0.05
  });
  slide10.addText('已完成', {
    x: 8.5, y: 0.35, w: 1, h: 0.25,
    fontSize: 10, bold: true, color: 'FFFFFF', fontFace: 'Arial', align: 'center'
  });
  
  slide10.addText('核心功能展示：数据可视化模块', {
    x: 0.5, y: 0.4, w: 8, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide10.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 功能描述
  slide10.addText('基于ECharts实现多维度数据可视化展示', {
    x: 0.5, y: 1.2, w: 9, h: 0.4,
    fontSize: 14, color: '4A5568', fontFace: 'Arial'
  });
  
  // 四种图表类型
  const chartTypes = [
    { title: '情感分布饼图', desc: '正面/负面/中性比例', color: '4299E1' },
    { title: '词云图', desc: '高频关键词展示', color: '48BB78' },
    { title: '主题分布柱状图', desc: '各主题评论数量', color: 'ED8936' },
    { title: '情感趋势折线图', desc: '时间维度情感变化', color: '9F7AEA' }
  ];
  
  chartTypes.forEach((chart, i) => {
    const x = 0.5 + (i % 2) * 4.7;
    const y = 1.7 + Math.floor(i / 2) * 1.8;
    
    slide10.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
      x: x, y: y, w: 4.4, h: 1.5, 
      fill: { color: 'FFFFFF' },
      shadow: { type: 'outer', blur: 2, offset: 1, angle: 45, opacity: 0.1 },
      rectRadius: 0.08
    });
    
    // 图标占位
    slide10.addShape(pptx.shapes.OVAL, { 
      x: x + 0.2, y: y + 0.3, w: 0.8, h: 0.8, 
      fill: { color: chart.color },
      line: { color: chart.color, width: 0 }
    });
    
    slide10.addText(chart.title, {
      x: x + 1.2, y: y + 0.35, w: 3, h: 0.4,
      fontSize: 14, bold: true, color: '2D3748', fontFace: 'Arial'
    });
    
    slide10.addText(chart.desc, {
      x: x + 1.2, y: y + 0.75, w: 3, h: 0.35,
      fontSize: 12, color: '718096', fontFace: 'Arial'
    });
  });

  // ========== 幻灯片11: 进度安排 ==========
  const slide11 = pptx.addSlide();
  slide11.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide11.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide11.addText('05  进度安排', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide11.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 进度表格
  const scheduleData = [
    [
      { text: '阶段', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } },
      { text: '时间', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } },
      { text: '主要任务', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } },
      { text: '状态', options: { fill: { color: '1A365D' }, color: 'FFFFFF', bold: true, align: 'center' } }
    ],
    ['第一阶段', '2026.01 - 2026.02', '需求分析、系统设计、数据库设计', { text: '已完成', options: { color: '38A169' } }],
    ['第二阶段', '2026.02 - 2026.03', '后端框架搭建、数据库建表', { text: '已完成', options: { color: '38A169' } }],
    ['第三阶段', '2026.03', '情感分析模块开发', { text: '进行中', options: { color: 'D69E2E' } }],
    ['第四阶段', '2026.03 - 2026.04', '主题挖掘模块开发', '待开始'],
    ['第五阶段', '2026.04 - 2026.05', '前端界面开发、可视化实现', '待开始'],
    ['第六阶段', '2026.05 - 2026.06', '系统集成测试、论文撰写', '待开始']
  ];
  
  slide11.addTable(scheduleData, {
    x: 0.5, y: 1.2, w: 9, h: 3.8,
    colW: [1.3, 2, 4.2, 1.5],
    border: { pt: 0.5, color: 'E2E8F0' },
    fontFace: 'Arial',
    fontSize: 11,
    align: 'center',
    valign: 'middle'
  });
  
  // 当前进度说明
  slide11.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
    x: 0.5, y: 5.1, w: 8.9, h: 0.4, 
    fill: { color: 'FEF3C7' },
    rectRadius: 0.05
  });
  slide11.addText('当前进度：已完成系统基础架构搭建和情感分析核心功能开发', {
    x: 0.7, y: 5.15, w: 8.5, h: 0.3,
    fontSize: 11, color: '92400E', fontFace: 'Arial'
  });

  // ========== 幻灯片12: 预期成果 ==========
  const slide12 = pptx.addSlide();
  slide12.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide12.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide12.addText('05  预期成果', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide12.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  // 成果卡片
  const achievements = [
    { icon: '💻', title: '系统软件', desc: '完整的电商评论挖掘系统\n（前后端+数据库）' },
    { icon: '📊', title: '分析模型', desc: '情感分类模型\n主题挖掘模型' },
    { icon: '📝', title: '毕业论文', desc: '符合学术规范的\n毕业设计论文' },
    { icon: '📖', title: '技术文档', desc: '需求文档、设计文档\n用户手册、测试报告' }
  ];
  
  achievements.forEach((item, i) => {
    const x = 0.5 + i * 2.35;
    slide12.addShape(pptx.shapes.ROUNDED_RECTANGLE, { 
      x: x, y: 1.3, w: 2.2, h: 2.5, 
      fill: { color: 'FFFFFF' },
      shadow: { type: 'outer', blur: 3, offset: 2, angle: 45, opacity: 0.12 },
      rectRadius: 0.1
    });
    
    slide12.addText(item.icon, {
      x: x, y: 1.5, w: 2.2, h: 0.5,
      fontSize: 28, fontFace: 'Arial', align: 'center'
    });
    
    slide12.addText(item.title, {
      x: x + 0.1, y: 2.1, w: 2, h: 0.4,
      fontSize: 14, bold: true, color: '1A365D', fontFace: 'Arial', align: 'center'
    });
    
    slide12.addText(item.desc, {
      x: x + 0.1, y: 2.55, w: 2, h: 1.0,
      fontSize: 11, color: '718096', fontFace: 'Arial', align: 'center', lineSpacing: 18
    });
  });
  
  // 性能指标
  slide12.addText('预期性能指标', {
    x: 0.5, y: 4.0, w: 4, h: 0.4,
    fontSize: 14, bold: true, color: 'ED8936', fontFace: 'Arial'
  });
  
  const metrics = [
    '• 情感分类准确率 ≥ 80%',
    '• 页面响应时间 < 3秒',
    '• 支持批量处理 ≥ 100条/分钟'
  ];
  
  slide12.addText(metrics.join('\n'), {
    x: 0.5, y: 4.4, w: 9, h: 1.0,
    fontSize: 12, color: '4A5568', fontFace: 'Arial', lineSpacing: 22
  });

  // ========== 幻灯片13: 参考文献 ==========
  const slide13 = pptx.addSlide();
  slide13.addImage({ path: path.join(workDir, 'bg-content.png'), x: 0, y: 0, w: 10, h: 5.625 });
  slide13.addShape(pptx.shapes.RECTANGLE, { x: 0, y: 0, w: 0.15, h: 5.625, fill: { color: '1A365D' } });
  
  slide13.addText('06  参考文献', {
    x: 0.5, y: 0.4, w: 6, h: 0.6,
    fontSize: 26, bold: true, color: '1A365D', fontFace: 'Arial'
  });
  slide13.addShape(pptx.shapes.RECTANGLE, { x: 0.5, y: 0.92, w: 1.2, h: 0.06, fill: { color: 'ED8936' } });
  
  const references = [
    '[1] Pang B, Lee L. Opinion mining and sentiment analysis[J]. Foundations and Trends in Information Retrieval, 2008.',
    '[2] 刘兵. 情感分析：挖掘观点、情感和情绪[M]. 机械工业出版社, 2017.',
    '[3] Blei D M, Ng A Y, Jordan M I. Latent Dirichlet Allocation[J]. Journal of Machine Learning Research, 2003.',
    '[4] 李芸. 基于情感分析的商品评论分析系统的设计与实现[D]. 电子科技大学, 2020.',
    '[5] 基于深度学习的中文情感分析研究综述[J]. 计算机学报, 2021.',
    '[6] Python编程：从入门到实践（第3版）[M]. 人民邮电出版社, 2023.',
    '[7] Flask Web开发实战[M]. 电子工业出版社, 2019.',
    '[8] 自然语言处理实战[M]. 人民邮电出版社, 2020.'
  ];
  
  references.forEach((ref, i) => {
    slide13.addText(ref, {
      x: 0.5, y: 1.2 + i * 0.52, w: 9, h: 0.5,
      fontSize: 11, color: '4A5568', fontFace: 'Arial'
    });
  });

  // ========== 幻灯片14: 结束页 ==========
  const slide14 = pptx.addSlide();
  slide14.addImage({ path: path.join(workDir, 'bg-cover.png'), x: 0, y: 0, w: 10, h: 5.625 });
  
  // 装饰线条
  slide14.addShape(pptx.shapes.RECTANGLE, { x: 4.25, y: 1.8, w: 1.5, h: 0.08, fill: { color: 'ED8936' } });
  
  slide14.addText('感谢聆听', {
    x: 0, y: 2.0, w: 10, h: 0.8,
    fontSize: 42, bold: true, color: 'FFFFFF', fontFace: 'Arial', align: 'center'
  });
  
  slide14.addText('恳请各位老师批评指正', {
    x: 0, y: 2.8, w: 10, h: 0.5,
    fontSize: 18, color: 'E2E8F0', fontFace: 'Arial', align: 'center'
  });
  
  slide14.addShape(pptx.shapes.RECTANGLE, { x: 4.25, y: 3.4, w: 1.5, h: 0.08, fill: { color: 'ED8936' } });

  // 保存文件
  const outputPath = 'C:\\Users\\86175\\Desktop\\iflow\\ecommerce_review_mining\\docs\\开题报告.pptx';
  await pptx.writeFile({ fileName: outputPath });
  console.log('PPT created successfully:', outputPath);
}

main().catch(console.error);
