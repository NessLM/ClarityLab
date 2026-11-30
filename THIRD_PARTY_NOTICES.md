# LIME / DUAL references

PhotoFix's bounded low-light implementation was informed by:

- Xiaojie Guo, *LIME: A Method for Low-light IMage Enhancement*: https://arxiv.org/abs/1605.05034
- Souhaib Attaiki's Python LIME/DUAL implementation: https://github.com/pvnieo/Low-light-Image-Enhancement

ClarityLab uses a bounded, matrix-free weighted least-squares solver on a reduced illumination map, bounded RGB gain, and luminance-based exposure fusion. It is an adaptation, not a claim of identical output to the reference implementations or papers.

The upstream implementation is provided under the following notice:

MIT License

Copyright (c) 2020 Souhaib Attaiki

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
