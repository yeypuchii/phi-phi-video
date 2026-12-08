import {makeProject} from '@revideo/core';
import main from './scenes/main?scene';

// Size is the canvas in pixels: 1920x1080 for 16:9, 1080x1920 for 9:16.
export default makeProject({scenes: [main], settings: {shared: {size: {x: 1920, y: 1080}}}});
