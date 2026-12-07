### Issue type

Bug

### Have you reproduced the bug with TensorFlow Nightly?

Yes (reproduced on 2.21.0 and identical logic on master)

### Source

binary

### TensorFlow version

2.21.0 / master

### Custom code

Yes

### OS platform and distribution

Windows 11 / Linux (platform-agnostic Python ops)

### Python version

3.10 / 3.11 / 3.12

### Current behavior?

In TensorFlow 2, calling `tf.image.draw_bounding_boxes(images, boxes)` without specifying `colors` raises a `TypeError`:
`TypeError: draw_bounding_boxes_v2() missing 1 required positional argument: 'colors'`

However, the internal implementation in `tensorflow/python/ops/image_ops_impl.py:5968` was explicitly designed to handle `colors is None` by delegating to the v1 C++ kernel `gen_image_ops.draw_bounding_boxes(images, boxes, name)`:
```python
  if colors is None:
    return gen_image_ops.draw_bounding_boxes(images, boxes, name)
  return gen_image_ops.draw_bounding_boxes_v2(images, boxes, colors, name)
```
The v1 op in C++ has a built-in default color table that cycles through standard colors (red, green, blue, yellow, etc.) when `colors` is not provided. Furthermore, in TensorFlow 1.x, `colors` was optional (`def draw_bounding_boxes(images, boxes, name=None, colors=None):`).

Because `draw_bounding_boxes_v2` declares `def draw_bounding_boxes_v2(images, boxes, colors, name=None):` without a default value `=None` for `colors`, calling `tf.image.draw_bounding_boxes(img, boxes)` fails unless the user explicitly passes `colors=None`.

### Expected behavior

`colors` should be optional in `tf.image.draw_bounding_boxes`, defaulting to `None` so that the default color cycling table is used when omitted without throwing `TypeError`.

### Standalone code to reproduce the issue

```python
import tensorflow as tf

images = tf.zeros([1, 10, 10, 3], dtype=tf.float32)
boxes = tf.constant([[[0.1, 0.1, 0.9, 0.9]]], dtype=tf.float32)

# Case 1: Calling without colors (fails with TypeError)
try:
  res = tf.image.draw_bounding_boxes(images, boxes)
  print("Omitted colors succeeded:", res.shape)
except TypeError as e:
  print("Omitted colors failed:", e)

# Case 2: Calling with colors=None works
res_none = tf.image.draw_bounding_boxes(images, boxes, colors=None)
print("Explicit colors=None succeeded:", res_none.shape)
```

### Relevant log output

```shell
Omitted colors failed: draw_bounding_boxes_v2() missing 1 required positional argument: 'colors'
Explicit colors=None succeeded: (1, 10, 10, 3)
```

I have a fix ready with unit tests in `draw_bounding_box_op_test.py` and will open a PR.
