import {Circle, Txt, makeScene2D} from '@revideo/2d';
import {all, createRef, waitFor} from '@revideo/core';

// Motion Canvas API: generator scenes, signals, `yield*` tweens. Docs: https://docs.re.video
export default makeScene2D('main', function* (view) {
  const dot = createRef<Circle>();
  const label = createRef<Txt>();
  view.fill('#101014');
  view.add(
    <>
      <Circle ref={dot} size={160} fill="#d4a24c" />
      <Txt ref={label} y={220} fill="#f4f1ea" fontSize={64} fontFamily="Georgia" opacity={0} text="Replace me" />
    </>,
  );
  yield* all(dot().scale(1.6, 1.2), label().opacity(1, 1.2));
  yield* waitFor(1);
});
