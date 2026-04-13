const pptxgen = require('pptxgenjs');
const html2pptx = require('C:/Users/86175/.iflow/skills/pptx/scripts/html2pptx');
const path = require('path');

async function createPresentation() {
    const pptx = new pptxgen();
    pptx.layout = 'LAYOUT_16x9';
    pptx.author = '本科毕业设计';
    pptx.title = '基于自然语言处理技术的电商评论挖掘系统开题报告';
    pptx.subject = '开题报告';

    const slidesDir = 'C:/Users/86175/Desktop/iflow/ecommerce_review_mining/docs/slides';

    // Convert all 8 HTML slides
    for (let i = 1; i <= 8; i++) {
        const htmlFile = path.join(slidesDir, `slide${i}.html`);
        console.log(`Processing slide ${i}...`);
        await html2pptx(htmlFile, pptx);
    }

    // Save the presentation
    const outputPath = 'C:/Users/86175/Desktop/iflow/ecommerce_review_mining/docs/开题报告.pptx';
    await pptx.writeFile({ fileName: outputPath });
    console.log(`Presentation saved to: ${outputPath}`);
}

createPresentation().catch(console.error);
