import com.sun.source.tree.*;
import com.sun.source.util.*;
import javax.tools.*;
import javax.lang.model.element.ExecutableElement;
import java.util.*;

// Narrow adapter: direct callers of one unambiguous method in a single Java source file.
public class Scan {
    public static void main(String[] args) throws Exception {
        var compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) throw new IllegalStateException("JDK required");
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try(var fm = compiler.getStandardFileManager(diagnostics, Locale.ROOT, null)) {
            var task = (JavacTask) compiler.getTask(null,fm,diagnostics,List.of("-proc:none"),null,
                    fm.getJavaFileObjects(args[0]));
            var units = task.parse();
            task.analyze();
            if(diagnostics.getDiagnostics().stream().anyMatch(d -> d.getKind()==Diagnostic.Kind.ERROR))
                throw new IllegalStateException(diagnostics.getDiagnostics().toString());
            var trees=Trees.instance(task);
            var target=task.getElements().getTypeElement(args[1]).getEnclosedElements().stream()
                .filter(e -> e instanceof ExecutableElement && e.getSimpleName().contentEquals(args[2]))
                .toList();
            if(target.size()!=1) throw new IllegalArgumentException("Unknown or ambiguous root method");
            for (var unit:units) {
                new TreePathScanner<Void,ExecutableElement>() {
                    @Override public Void visitMethod(MethodTree n,ExecutableElement unused) {
                        return super.visitMethod(n,(ExecutableElement)trees.getElement(getCurrentPath()));
                    }
                    @Override public Void visitMethodInvocation(MethodInvocationTree n,ExecutableElement owner) {
                        if(target.get(0).equals(trees.getElement(getCurrentPath())))
                            System.out.println("caller "+owner.getSimpleName());
                        return super.visitMethodInvocation(n,owner);
                    }
                    @Override public Void visitBinary(BinaryTree n,ExecutableElement owner) {
                        if(target.get(0).equals(owner) && n.getLeftOperand() instanceof IdentifierTree id &&
                                n.getRightOperand() instanceof LiteralTree l && l.getValue() instanceof Integer value)
                            System.out.println("comparison "+id.getName()+" "+n.getKind()+" "+value);
                        return super.visitBinary(n,owner);
                    }
                }.scan(unit,null);
            }
        }
    }
}
