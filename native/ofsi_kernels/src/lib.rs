//! Noyaux natifs OPTIONNELS de l'adaptateur OFSI (prototype STR-060). Module Node-API ecrit SANS dependance : les symboles napi_* sont fournis par
//! le processus Node au chargement (process.dlopen / require d'un .node). Appel par LOT sur des tampons contigus (jamais par tuile).
//! La voie TypeScript reste la reference et le repli automatique (adapter/fast.mts) ; l'egalite est verifiee par perf/native_check.mts et perf/diff_engine.py.
#![allow(non_camel_case_types)]
use std::ffi::{c_char, c_void};
use std::ptr;

type napi_env = *mut c_void;
type napi_value = *mut c_void;
type napi_callback_info = *mut c_void;
type napi_status = i32;
type napi_callback = unsafe extern "C" fn(napi_env, napi_callback_info) -> napi_value;

extern "C" {
    fn napi_get_cb_info(env: napi_env, info: napi_callback_info, argc: *mut usize, argv: *mut napi_value, this: *mut napi_value, data: *mut *mut c_void) -> napi_status;
    fn napi_get_typedarray_info(env: napi_env, v: napi_value, ty: *mut i32, len: *mut usize, data: *mut *mut c_void, ab: *mut napi_value, off: *mut usize) -> napi_status;
    fn napi_get_value_int32(env: napi_env, v: napi_value, out: *mut i32) -> napi_status;
    fn napi_create_arraybuffer(env: napi_env, len: usize, data: *mut *mut c_void, out: *mut napi_value) -> napi_status;
    fn napi_create_typedarray(env: napi_env, ty: i32, len: usize, ab: napi_value, off: usize, out: *mut napi_value) -> napi_status;
    fn napi_create_function(env: napi_env, name: *const c_char, len: usize, cb: napi_callback, data: *mut c_void, out: *mut napi_value) -> napi_status;
    fn napi_set_named_property(env: napi_env, obj: napi_value, name: *const c_char, v: napi_value) -> napi_status;
    fn napi_get_undefined(env: napi_env, out: *mut napi_value) -> napi_status;
    fn napi_throw_error(env: napi_env, code: *const c_char, msg: *const c_char) -> napi_status;
}

const T_U8: i32 = 1;
const T_U16: i32 = 4;
const T_I32: i32 = 5;
const T_U32: i32 = 6;

unsafe fn args<const N: usize>(env: napi_env, info: napi_callback_info) -> [napi_value; N] {
    let mut argc = N; let mut argv = [ptr::null_mut(); N];
    napi_get_cb_info(env, info, &mut argc, argv.as_mut_ptr(), ptr::null_mut(), ptr::null_mut());
    argv
}
/// Vue sur un TypedArray du type attendu ; None si le type ne correspond pas.
unsafe fn ta<T>(env: napi_env, v: napi_value, want: i32) -> Option<&'static mut [T]> {
    let (mut ty, mut len, mut data, mut off) = (0i32, 0usize, ptr::null_mut::<c_void>(), 0usize);
    if napi_get_typedarray_info(env, v, &mut ty, &mut len, &mut data, ptr::null_mut(), &mut off) != 0 || ty != want { return None; }
    if len == 0 { return Some(&mut []); }
    Some(std::slice::from_raw_parts_mut(data as *mut T, len))
}
unsafe fn int(env: napi_env, v: napi_value) -> i32 { let mut x = 0; napi_get_value_int32(env, v, &mut x); x }
unsafe fn undef(env: napi_env) -> napi_value { let mut u = ptr::null_mut(); napi_get_undefined(env, &mut u); u }
unsafe fn throw(env: napi_env, msg: &'static [u8]) -> napi_value { napi_throw_error(env, ptr::null(), msg.as_ptr() as *const c_char); undef(env) }

/// Coeur pur (testable sans Node) : composantes 4-connexes de `mask`, numerotees dans l'ordre de leur premiere tuile en balayage ligne par ligne
/// (meme numerotation que l'algorithme de reference de daemon.mts / cands.mts). Ecrit -1 hors terre. Retourne les tailles.
pub fn label_land(mask: &[u8], w: usize, h: usize, comp: &mut [i32]) -> Vec<u32> {
    let n = w * h; comp[..n].fill(-1);
    let mut sizes = Vec::new(); let mut st: Vec<u32> = Vec::with_capacity(4096);
    for s in 0..n {
        if mask[s] == 0 || comp[s] >= 0 { continue; }
        let id = sizes.len() as i32; let mut cnt = 0u32; comp[s] = id; st.push(s as u32);
        while let Some(i) = st.pop() {
            let i = i as usize; cnt += 1; let cx = i % w;
            if cx + 1 < w && comp[i + 1] < 0 && mask[i + 1] != 0 { comp[i + 1] = id; st.push((i + 1) as u32); }
            if cx > 0 && comp[i - 1] < 0 && mask[i - 1] != 0 { comp[i - 1] = id; st.push((i - 1) as u32); }
            if i + w < n && comp[i + w] < 0 && mask[i + w] != 0 { comp[i + w] = id; st.push((i + w) as u32); }
            if i >= w && comp[i - w] < 0 && mask[i - w] != 0 { comp[i - w] = id; st.push((i - w) as u32); }
        }
        sizes.push(cnt);
    }
    sizes
}

/// labelLand(mask: Uint8Array, W, H, comp: Int32Array) -> Uint32Array (tailles)
unsafe extern "C" fn js_label_land(env: napi_env, info: napi_callback_info) -> napi_value {
    let a = args::<4>(env, info);
    let (Some(mask), Some(comp)) = (ta::<u8>(env, a[0], T_U8), ta::<i32>(env, a[3], T_I32)) else { return throw(env, b"labelLand: types attendus (Uint8Array, W, H, Int32Array)\0"); };
    let (w, h) = (int(env, a[1]).max(0) as usize, int(env, a[2]).max(0) as usize);
    if mask.len() < w * h || comp.len() < w * h { return throw(env, b"labelLand: tampons trop courts\0"); }
    let sizes = label_land(mask, w, h, comp);
    let (mut data, mut ab, mut out) = (ptr::null_mut::<c_void>(), ptr::null_mut(), ptr::null_mut());
    napi_create_arraybuffer(env, sizes.len() * 4, &mut data, &mut ab);
    if !sizes.is_empty() { ptr::copy_nonoverlapping(sizes.as_ptr(), data as *mut u32, sizes.len()); }
    napi_create_typedarray(env, T_U32, sizes.len(), ab, 0, &mut out);
    out
}

/// Coeur pur : pour chaque cellule c, compte parmi refs[start[c]..start[c+1]] les tuiles possedees par moi / un allie / un autre (proprietaire = state & 0xfff, 0 = personne).
pub fn grid_count(state: &[u16], refs: &[i32], start: &[i32], me: i32, ally: &[u8], out: &mut [i32]) {
    let cells = start.len() - 1;
    for c in 0..cells {
        let (mut mine, mut al, mut foe) = (0i32, 0i32, 0i32);
        for k in start[c] as usize..start[c + 1] as usize {
            let o = (state[refs[k] as usize] & 0xfff) as i32;
            if o != 0 { if o == me { mine += 1 } else if ally[o as usize] != 0 { al += 1 } else { foe += 1 } }
        }
        out[3 * c] = mine; out[3 * c + 1] = al; out[3 * c + 2] = foe;
    }
}

/// gridCount(state: Uint16Array, refs: Int32Array, start: Int32Array, me: int (-1 = aucun), ally: Uint8Array(4096), out: Int32Array(3*cellules))
unsafe extern "C" fn js_grid_count(env: napi_env, info: napi_callback_info) -> napi_value {
    let a = args::<6>(env, info);
    let (Some(state), Some(refs), Some(start), Some(ally), Some(out)) = (ta::<u16>(env, a[0], T_U16), ta::<i32>(env, a[1], T_I32), ta::<i32>(env, a[2], T_I32), ta::<u8>(env, a[4], T_U8), ta::<i32>(env, a[5], T_I32))
        else { return throw(env, b"gridCount: types attendus (Uint16Array, Int32Array, Int32Array, int, Uint8Array, Int32Array)\0"); };
    let me = int(env, a[3]);
    if start.is_empty() || ally.len() < 4096 || out.len() < 3 * (start.len() - 1) { return throw(env, b"gridCount: tailles incoherentes\0"); }
    let last = start[start.len() - 1];
    if last < 0 || last as usize > refs.len() || refs[..last as usize].iter().any(|&r| r < 0 || r as usize >= state.len()) { return throw(env, b"gridCount: indice hors bornes\0"); }
    grid_count(state, refs, start, me, ally, out);
    undef(env)
}

/// noop(x: Uint8Array) : mesure du cout fixe du pont JS -> natif (decodage d'un TypedArray inclus).
unsafe extern "C" fn js_noop(env: napi_env, info: napi_callback_info) -> napi_value {
    let a = args::<1>(env, info); let _ = ta::<u8>(env, a[0], T_U8); undef(env)
}

unsafe fn export(env: napi_env, exports: napi_value, name: &'static [u8], f: napi_callback) {
    let mut v = ptr::null_mut();
    napi_create_function(env, name.as_ptr() as *const c_char, name.len() - 1, f, ptr::null_mut(), &mut v);
    napi_set_named_property(env, exports, name.as_ptr() as *const c_char, v);
}

#[no_mangle]
pub unsafe extern "C" fn napi_register_module_v1(env: napi_env, exports: napi_value) -> napi_value {
    export(env, exports, b"labelLand\0", js_label_land);
    export(env, exports, b"gridCount\0", js_grid_count);
    export(env, exports, b"noop\0", js_noop);
    exports
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn labels_in_scan_order() {
        // 0 1 1 0 / 1 0 1 0 / 1 0 0 1
        let m = [0u8, 1, 1, 0, 1, 0, 1, 0, 1, 0, 0, 1]; let mut c = [0i32; 12];
        let s = label_land(&m, 4, 3, &mut c);
        assert_eq!(s, vec![3, 2, 1]);
        assert_eq!(c, [-1, 0, 0, -1, 1, -1, 0, -1, 1, -1, -1, 2]);
    }
    #[test]
    fn grid_counts() {
        let state = [0u16, 1, 2, 3 | 0x2000, 1]; let refs = [0, 1, 2, 3, 4]; let start = [0, 3, 5]; let mut ally = vec![0u8; 4096]; ally[2] = 1; let mut out = [0i32; 6];
        grid_count(&state, &refs, &start, 1, &ally, &mut out);
        assert_eq!(out, [1, 1, 0, 1, 0, 1]);
    }
}
