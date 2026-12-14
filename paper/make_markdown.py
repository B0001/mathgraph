"""Build a Markdown reading copy from the compiled REVTeX source (requires pandoc)."""
from pathlib import Path
import re
import subprocess

paper = Path(__file__).resolve().parent
aux = (paper / 'main.aux').read_text()
labels = dict(re.findall(r'\\newlabel\{([^@}]+)\}\{\{([^}]*)\}', aux))
refs = dict(re.findall(r'\\bibcite\{([^}]+)\}\{\{(\d+)\}', aux))
kinds = dict(thm="Theorem", rem="Remark", cor="Corollary", tab="Table", sec="Section",
             app="Appendix", fig="Figure", eq="Equation")


def reference(tag):
    return kinds[tag.split(':')[0]] + ' ' + labels[tag]


def section(m):
    return '\n' + (paper / Path(m[1]).with_suffix('.tex')).read_text() + '\n'


def heading(m):
    env, title, tag = m.groups()
    return '\n\\subsubsection*{' + (reference(tag) + '. ' if tag else '') + title + '}\n'


def convert(text):
    return subprocess.run(['pandoc', '-f', 'latex', '-t', 'gfm+tex_math_dollars', '--wrap=none'],
                          text=True, input=text, check=True, stdout=subprocess.PIPE).stdout


main = (paper / 'main.tex').read_text()
title = re.search(r'\\title\{(.*)\}', main)[1]
body = main.split(r'\begin{abstract}')[1].split(r'\end{document}')[0]
for _ in range(2):
    body = re.sub(r'\\input\{(.*?)\}', section, body)
body = body.replace(r'\end{abstract}', '').replace(r'\maketitle', '').replace(r'\appendix', '')
body = re.sub(r'\\section\{(.*?)\}\\label\{(.*?)\}', lambda m: r'\section{' + labels[m[2]] + '. ' + m[1] + '}', body)
body = re.sub(r'\\begin\{(theorem|corollary|remark|proof)\}\[(.*?)\](?:\\label(?:\[remark\])?\{(.*?)\})?', heading, body)
body = re.sub(r'\\end\{(theorem|corollary|remark|proof)\}', '\n', body)
body = re.sub(r'\\[cC]ref\{(.*?)\}', lambda m: ', '.join(map(reference, m[1].split(','))), body)
body = re.sub(r'\\eqref\{(.*?)\}', lambda m: '(' + labels[m[1]] + ')', body)
body = re.sub(r'\\cite\{(.*?)\}', lambda m: '[' + ', '.join(refs[x] for x in m[1].split(',')) + ']', body)
body = re.sub(r'\\begin\{thebibliography\}\{99\}', r'\\section{References}', body)
body = body.replace(r'\end{thebibliography}', '')
body = re.sub(r'\\bibitem\{(.*?)\}', lambda m: '\n[' + refs[m[1]] + '] ', body)
body = re.sub(r'\\item\[(T\d)\]', r'\\item \\textbf{\1.}', body)
body = body.replace(r'\begin{ruledtabular}', '').replace(r'\end{ruledtabular}', '')
body = re.sub(r'\\setlength\{\\tabcolsep\}\{.*?\}', '', body)
body = body.replace(r'\begin{tabular}{p{0.42\textwidth}ll}',r'\begin{tabular}{lll}')
body = body.replace(r' & \multicolumn{2}{c}{support} & & & \\', '').replace(' & max & median &', ' & max support & median support &')
body = body.replace(r'\multicolumn{2}{c}{$N_{\rm guar}$: floor, Thm.~1}',r'$N_{\rm guar}$ floor & Thm.~1')
body = re.sub(r'\\begin\{table\*?\}.*?\\caption\{(.*?)\}\\label\{(tab:.*?)\}',lambda m: '\n\\textbf{' + reference(m[2]) + '.} ' + m[1] + '\n\n',body,flags=re.S)
body = re.sub(r'\\end\{table\*?\}', '\n', body)
body = re.sub(r'\\begin\{figure\*?\}.*?\\includegraphics.*?\{(figures/.*?)\}.*?\\caption\{(.*?)\}\s*\\label\{(fig:.*?)\}.*?\\end\{figure\*?\}',
              lambda m: '\n\\href{../paper/' + m[1] + '}{' + reference(m[3]) + '}. ' + m[2] + '\n',body,flags=re.S)
body = body.replace(r'\paragraph*', r'\subsubsection*')
body = body.replace(r'$|\Delta E|/\mu$', r'$\lvert\Delta E\rvert/\mu$')
body = body.replace(r'\label{eq:block}',r'\tag{' + labels['eq:block'] + '}')
macros = '\n'.join(line for line in main.splitlines() if line.startswith(r'\newcommand'))
md = convert(macros + '\n' + r'\section{Abstract}' + body)
md = md.replace('### ', '## ').replace(r'\begin{equation}' + '\n', '').replace('\n' + r'\end{equation}', '')
md = md.replace('{gather*}', '{gathered}')
print('# ' + title + '\n')
print(re.sub(r'^(#+) ', r'#\1 ', md, flags=re.M).strip())
