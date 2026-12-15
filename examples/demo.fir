; ============================================================
; 最小可读的 FIRRTL 示例（手写，用于观察 fir2pyc 的输入/输出）
; 注释必须独占一行（分号开头）；行尾注释当前解析器不支持
; ============================================================
FIRRTL version 1.1.0
circuit Demo :
  module Counter :
    input clock : Clock
    input reset : Reset
    input en    : UInt<1>
    input step  : UInt<8>
    output count : UInt<8>

    ; ---- 寄存器：更新靠 connect，不是 always 块 ----
    reg cnt : UInt<8>, clock

    ; ---- 带使能：条件赋值，when 会降低成 mux 链 ----
    node nxt = add(cnt, step)
    when en :
      cnt <= nxt
    else :
      cnt <= cnt

    ; ---- 位宽操作：拼接 / 取位 / 截断 ----
    node wide = cat(cnt, step)
    node lo   = bits(wide, 7, 0)
    node hi   = bits(wide, 15, 8)
    node sum  = tail(add(lo, hi), 1)

    ; ---- 比较与 mux ----
    node is_max = eq(cnt, UInt<8>("hff"))
    node sel    = mux(is_max, UInt<8>("h0"), sum)

    ; ---- 输出：last-connect-wins（同一目标多次 connect，最后一行生效）----
    count <= UInt<8>("h0")
    count <= sel

  ; ---------------- 父模块：实例化 + 端口连接 ----------------
  module Top :
    input clock : Clock
    input reset : Reset
    input enable : UInt<1>
    output out : UInt<8>

    inst c of Counter
    c.clock <= clock
    c.reset <= reset
    c.en    <= enable
    out     <= c.count
