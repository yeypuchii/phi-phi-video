// Headless render. The first run downloads a Chrome build and can fail once; run it again.
import {renderVideo} from '@revideo/renderer';

const file = await renderVideo({projectFile: './src/project.ts', settings: {outFile: 'shot.mp4', outDir: './out', logProgress: false}});
console.log(file);
