var Gv=Object.defineProperty;var Wv=(s,e,t)=>e in s?Gv(s,e,{enumerable:!0,configurable:!0,writable:!0,value:t}):s[e]=t;var Pm=(s,e,t)=>Wv(s,typeof e!="symbol"?e+"":e,t);(function(){const e=document.createElement("link").relList;if(e&&e.supports&&e.supports("modulepreload"))return;for(const o of document.querySelectorAll('link[rel="modulepreload"]'))r(o);new MutationObserver(o=>{for(const l of o)if(l.type==="childList")for(const d of l.addedNodes)d.tagName==="LINK"&&d.rel==="modulepreload"&&r(d)}).observe(document,{childList:!0,subtree:!0});function t(o){const l={};return o.integrity&&(l.integrity=o.integrity),o.referrerPolicy&&(l.referrerPolicy=o.referrerPolicy),o.crossOrigin==="use-credentials"?l.credentials="include":o.crossOrigin==="anonymous"?l.credentials="omit":l.credentials="same-origin",l}function r(o){if(o.ep)return;o.ep=!0;const l=t(o);fetch(o.href,l)}})();function lg(s){return s&&s.__esModule&&Object.prototype.hasOwnProperty.call(s,"default")?s.default:s}var ld={exports:{}},Qo={},cd={exports:{}},St={};/**
 * @license React
 * react.production.min.js
 *
 * Copyright (c) Facebook, Inc. and its affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */var Lm;function Xv(){if(Lm)return St;Lm=1;var s=Symbol.for("react.element"),e=Symbol.for("react.portal"),t=Symbol.for("react.fragment"),r=Symbol.for("react.strict_mode"),o=Symbol.for("react.profiler"),l=Symbol.for("react.provider"),d=Symbol.for("react.context"),u=Symbol.for("react.forward_ref"),h=Symbol.for("react.suspense"),g=Symbol.for("react.memo"),v=Symbol.for("react.lazy"),_=Symbol.iterator;function y(F){return F===null||typeof F!="object"?null:(F=_&&F[_]||F["@@iterator"],typeof F=="function"?F:null)}var M={isMounted:function(){return!1},enqueueForceUpdate:function(){},enqueueReplaceState:function(){},enqueueSetState:function(){}},E=Object.assign,w={};function S(F,re,Re){this.props=F,this.context=re,this.refs=w,this.updater=Re||M}S.prototype.isReactComponent={},S.prototype.setState=function(F,re){if(typeof F!="object"&&typeof F!="function"&&F!=null)throw Error("setState(...): takes an object of state variables to update or a function which returns an object of state variables.");this.updater.enqueueSetState(this,F,re,"setState")},S.prototype.forceUpdate=function(F){this.updater.enqueueForceUpdate(this,F,"forceUpdate")};function p(){}p.prototype=S.prototype;function N(F,re,Re){this.props=F,this.context=re,this.refs=w,this.updater=Re||M}var C=N.prototype=new p;C.constructor=N,E(C,S.prototype),C.isPureReactComponent=!0;var T=Array.isArray,B=Object.prototype.hasOwnProperty,O={current:null},I={key:!0,ref:!0,__self:!0,__source:!0};function U(F,re,Re){var Z,ce={},ge=null,fe=null;if(re!=null)for(Z in re.ref!==void 0&&(fe=re.ref),re.key!==void 0&&(ge=""+re.key),re)B.call(re,Z)&&!I.hasOwnProperty(Z)&&(ce[Z]=re[Z]);var Ae=arguments.length-2;if(Ae===1)ce.children=Re;else if(1<Ae){for(var be=Array(Ae),We=0;We<Ae;We++)be[We]=arguments[We+2];ce.children=be}if(F&&F.defaultProps)for(Z in Ae=F.defaultProps,Ae)ce[Z]===void 0&&(ce[Z]=Ae[Z]);return{$$typeof:s,type:F,key:ge,ref:fe,props:ce,_owner:O.current}}function P(F,re){return{$$typeof:s,type:F.type,key:re,ref:F.ref,props:F.props,_owner:F._owner}}function b(F){return typeof F=="object"&&F!==null&&F.$$typeof===s}function z(F){var re={"=":"=0",":":"=2"};return"$"+F.replace(/[=:]/g,function(Re){return re[Re]})}var ee=/\/+/g;function q(F,re){return typeof F=="object"&&F!==null&&F.key!=null?z(""+F.key):re.toString(36)}function le(F,re,Re,Z,ce){var ge=typeof F;(ge==="undefined"||ge==="boolean")&&(F=null);var fe=!1;if(F===null)fe=!0;else switch(ge){case"string":case"number":fe=!0;break;case"object":switch(F.$$typeof){case s:case e:fe=!0}}if(fe)return fe=F,ce=ce(fe),F=Z===""?"."+q(fe,0):Z,T(ce)?(Re="",F!=null&&(Re=F.replace(ee,"$&/")+"/"),le(ce,re,Re,"",function(We){return We})):ce!=null&&(b(ce)&&(ce=P(ce,Re+(!ce.key||fe&&fe.key===ce.key?"":(""+ce.key).replace(ee,"$&/")+"/")+F)),re.push(ce)),1;if(fe=0,Z=Z===""?".":Z+":",T(F))for(var Ae=0;Ae<F.length;Ae++){ge=F[Ae];var be=Z+q(ge,Ae);fe+=le(ge,re,Re,be,ce)}else if(be=y(F),typeof be=="function")for(F=be.call(F),Ae=0;!(ge=F.next()).done;)ge=ge.value,be=Z+q(ge,Ae++),fe+=le(ge,re,Re,be,ce);else if(ge==="object")throw re=String(F),Error("Objects are not valid as a React child (found: "+(re==="[object Object]"?"object with keys {"+Object.keys(F).join(", ")+"}":re)+"). If you meant to render a collection of children, use an array instead.");return fe}function he(F,re,Re){if(F==null)return F;var Z=[],ce=0;return le(F,Z,"","",function(ge){return re.call(Re,ge,ce++)}),Z}function se(F){if(F._status===-1){var re=F._result;re=re(),re.then(function(Re){(F._status===0||F._status===-1)&&(F._status=1,F._result=Re)},function(Re){(F._status===0||F._status===-1)&&(F._status=2,F._result=Re)}),F._status===-1&&(F._status=0,F._result=re)}if(F._status===1)return F._result.default;throw F._result}var ue={current:null},j={transition:null},de={ReactCurrentDispatcher:ue,ReactCurrentBatchConfig:j,ReactCurrentOwner:O};function oe(){throw Error("act(...) is not supported in production builds of React.")}return St.Children={map:he,forEach:function(F,re,Re){he(F,function(){re.apply(this,arguments)},Re)},count:function(F){var re=0;return he(F,function(){re++}),re},toArray:function(F){return he(F,function(re){return re})||[]},only:function(F){if(!b(F))throw Error("React.Children.only expected to receive a single React element child.");return F}},St.Component=S,St.Fragment=t,St.Profiler=o,St.PureComponent=N,St.StrictMode=r,St.Suspense=h,St.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED=de,St.act=oe,St.cloneElement=function(F,re,Re){if(F==null)throw Error("React.cloneElement(...): The argument must be a React element, but you passed "+F+".");var Z=E({},F.props),ce=F.key,ge=F.ref,fe=F._owner;if(re!=null){if(re.ref!==void 0&&(ge=re.ref,fe=O.current),re.key!==void 0&&(ce=""+re.key),F.type&&F.type.defaultProps)var Ae=F.type.defaultProps;for(be in re)B.call(re,be)&&!I.hasOwnProperty(be)&&(Z[be]=re[be]===void 0&&Ae!==void 0?Ae[be]:re[be])}var be=arguments.length-2;if(be===1)Z.children=Re;else if(1<be){Ae=Array(be);for(var We=0;We<be;We++)Ae[We]=arguments[We+2];Z.children=Ae}return{$$typeof:s,type:F.type,key:ce,ref:ge,props:Z,_owner:fe}},St.createContext=function(F){return F={$$typeof:d,_currentValue:F,_currentValue2:F,_threadCount:0,Provider:null,Consumer:null,_defaultValue:null,_globalName:null},F.Provider={$$typeof:l,_context:F},F.Consumer=F},St.createElement=U,St.createFactory=function(F){var re=U.bind(null,F);return re.type=F,re},St.createRef=function(){return{current:null}},St.forwardRef=function(F){return{$$typeof:u,render:F}},St.isValidElement=b,St.lazy=function(F){return{$$typeof:v,_payload:{_status:-1,_result:F},_init:se}},St.memo=function(F,re){return{$$typeof:g,type:F,compare:re===void 0?null:re}},St.startTransition=function(F){var re=j.transition;j.transition={};try{F()}finally{j.transition=re}},St.unstable_act=oe,St.useCallback=function(F,re){return ue.current.useCallback(F,re)},St.useContext=function(F){return ue.current.useContext(F)},St.useDebugValue=function(){},St.useDeferredValue=function(F){return ue.current.useDeferredValue(F)},St.useEffect=function(F,re){return ue.current.useEffect(F,re)},St.useId=function(){return ue.current.useId()},St.useImperativeHandle=function(F,re,Re){return ue.current.useImperativeHandle(F,re,Re)},St.useInsertionEffect=function(F,re){return ue.current.useInsertionEffect(F,re)},St.useLayoutEffect=function(F,re){return ue.current.useLayoutEffect(F,re)},St.useMemo=function(F,re){return ue.current.useMemo(F,re)},St.useReducer=function(F,re,Re){return ue.current.useReducer(F,re,Re)},St.useRef=function(F){return ue.current.useRef(F)},St.useState=function(F){return ue.current.useState(F)},St.useSyncExternalStore=function(F,re,Re){return ue.current.useSyncExternalStore(F,re,Re)},St.useTransition=function(){return ue.current.useTransition()},St.version="18.3.1",St}var Dm;function Hh(){return Dm||(Dm=1,cd.exports=Xv()),cd.exports}/**
 * @license React
 * react-jsx-runtime.production.min.js
 *
 * Copyright (c) Facebook, Inc. and its affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */var Im;function Yv(){if(Im)return Qo;Im=1;var s=Hh(),e=Symbol.for("react.element"),t=Symbol.for("react.fragment"),r=Object.prototype.hasOwnProperty,o=s.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED.ReactCurrentOwner,l={key:!0,ref:!0,__self:!0,__source:!0};function d(u,h,g){var v,_={},y=null,M=null;g!==void 0&&(y=""+g),h.key!==void 0&&(y=""+h.key),h.ref!==void 0&&(M=h.ref);for(v in h)r.call(h,v)&&!l.hasOwnProperty(v)&&(_[v]=h[v]);if(u&&u.defaultProps)for(v in h=u.defaultProps,h)_[v]===void 0&&(_[v]=h[v]);return{$$typeof:e,type:u,key:y,ref:M,props:_,_owner:o.current}}return Qo.Fragment=t,Qo.jsx=d,Qo.jsxs=d,Qo}var Um;function $v(){return Um||(Um=1,ld.exports=Yv()),ld.exports}var m=$v(),Oe=Hh();const ha=lg(Oe);var Nl={},ud={exports:{}},jn={},dd={exports:{}},hd={};/**
 * @license React
 * scheduler.production.min.js
 *
 * Copyright (c) Facebook, Inc. and its affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */var Om;function qv(){return Om||(Om=1,(function(s){function e(j,de){var oe=j.length;j.push(de);e:for(;0<oe;){var F=oe-1>>>1,re=j[F];if(0<o(re,de))j[F]=de,j[oe]=re,oe=F;else break e}}function t(j){return j.length===0?null:j[0]}function r(j){if(j.length===0)return null;var de=j[0],oe=j.pop();if(oe!==de){j[0]=oe;e:for(var F=0,re=j.length,Re=re>>>1;F<Re;){var Z=2*(F+1)-1,ce=j[Z],ge=Z+1,fe=j[ge];if(0>o(ce,oe))ge<re&&0>o(fe,ce)?(j[F]=fe,j[ge]=oe,F=ge):(j[F]=ce,j[Z]=oe,F=Z);else if(ge<re&&0>o(fe,oe))j[F]=fe,j[ge]=oe,F=ge;else break e}}return de}function o(j,de){var oe=j.sortIndex-de.sortIndex;return oe!==0?oe:j.id-de.id}if(typeof performance=="object"&&typeof performance.now=="function"){var l=performance;s.unstable_now=function(){return l.now()}}else{var d=Date,u=d.now();s.unstable_now=function(){return d.now()-u}}var h=[],g=[],v=1,_=null,y=3,M=!1,E=!1,w=!1,S=typeof setTimeout=="function"?setTimeout:null,p=typeof clearTimeout=="function"?clearTimeout:null,N=typeof setImmediate<"u"?setImmediate:null;typeof navigator<"u"&&navigator.scheduling!==void 0&&navigator.scheduling.isInputPending!==void 0&&navigator.scheduling.isInputPending.bind(navigator.scheduling);function C(j){for(var de=t(g);de!==null;){if(de.callback===null)r(g);else if(de.startTime<=j)r(g),de.sortIndex=de.expirationTime,e(h,de);else break;de=t(g)}}function T(j){if(w=!1,C(j),!E)if(t(h)!==null)E=!0,se(B);else{var de=t(g);de!==null&&ue(T,de.startTime-j)}}function B(j,de){E=!1,w&&(w=!1,p(U),U=-1),M=!0;var oe=y;try{for(C(de),_=t(h);_!==null&&(!(_.expirationTime>de)||j&&!z());){var F=_.callback;if(typeof F=="function"){_.callback=null,y=_.priorityLevel;var re=F(_.expirationTime<=de);de=s.unstable_now(),typeof re=="function"?_.callback=re:_===t(h)&&r(h),C(de)}else r(h);_=t(h)}if(_!==null)var Re=!0;else{var Z=t(g);Z!==null&&ue(T,Z.startTime-de),Re=!1}return Re}finally{_=null,y=oe,M=!1}}var O=!1,I=null,U=-1,P=5,b=-1;function z(){return!(s.unstable_now()-b<P)}function ee(){if(I!==null){var j=s.unstable_now();b=j;var de=!0;try{de=I(!0,j)}finally{de?q():(O=!1,I=null)}}else O=!1}var q;if(typeof N=="function")q=function(){N(ee)};else if(typeof MessageChannel<"u"){var le=new MessageChannel,he=le.port2;le.port1.onmessage=ee,q=function(){he.postMessage(null)}}else q=function(){S(ee,0)};function se(j){I=j,O||(O=!0,q())}function ue(j,de){U=S(function(){j(s.unstable_now())},de)}s.unstable_IdlePriority=5,s.unstable_ImmediatePriority=1,s.unstable_LowPriority=4,s.unstable_NormalPriority=3,s.unstable_Profiling=null,s.unstable_UserBlockingPriority=2,s.unstable_cancelCallback=function(j){j.callback=null},s.unstable_continueExecution=function(){E||M||(E=!0,se(B))},s.unstable_forceFrameRate=function(j){0>j||125<j?console.error("forceFrameRate takes a positive int between 0 and 125, forcing frame rates higher than 125 fps is not supported"):P=0<j?Math.floor(1e3/j):5},s.unstable_getCurrentPriorityLevel=function(){return y},s.unstable_getFirstCallbackNode=function(){return t(h)},s.unstable_next=function(j){switch(y){case 1:case 2:case 3:var de=3;break;default:de=y}var oe=y;y=de;try{return j()}finally{y=oe}},s.unstable_pauseExecution=function(){},s.unstable_requestPaint=function(){},s.unstable_runWithPriority=function(j,de){switch(j){case 1:case 2:case 3:case 4:case 5:break;default:j=3}var oe=y;y=j;try{return de()}finally{y=oe}},s.unstable_scheduleCallback=function(j,de,oe){var F=s.unstable_now();switch(typeof oe=="object"&&oe!==null?(oe=oe.delay,oe=typeof oe=="number"&&0<oe?F+oe:F):oe=F,j){case 1:var re=-1;break;case 2:re=250;break;case 5:re=1073741823;break;case 4:re=1e4;break;default:re=5e3}return re=oe+re,j={id:v++,callback:de,priorityLevel:j,startTime:oe,expirationTime:re,sortIndex:-1},oe>F?(j.sortIndex=oe,e(g,j),t(h)===null&&j===t(g)&&(w?(p(U),U=-1):w=!0,ue(T,oe-F))):(j.sortIndex=re,e(h,j),E||M||(E=!0,se(B))),j},s.unstable_shouldYield=z,s.unstable_wrapCallback=function(j){var de=y;return function(){var oe=y;y=de;try{return j.apply(this,arguments)}finally{y=oe}}}})(hd)),hd}var km;function Kv(){return km||(km=1,dd.exports=qv()),dd.exports}/**
 * @license React
 * react-dom.production.min.js
 *
 * Copyright (c) Facebook, Inc. and its affiliates.
 *
 * This source code is licensed under the MIT license found in the
 * LICENSE file in the root directory of this source tree.
 */var Fm;function Zv(){if(Fm)return jn;Fm=1;var s=Hh(),e=Kv();function t(n){for(var i="https://reactjs.org/docs/error-decoder.html?invariant="+n,a=1;a<arguments.length;a++)i+="&args[]="+encodeURIComponent(arguments[a]);return"Minified React error #"+n+"; visit "+i+" for the full message or use the non-minified dev environment for full errors and additional helpful warnings."}var r=new Set,o={};function l(n,i){d(n,i),d(n+"Capture",i)}function d(n,i){for(o[n]=i,n=0;n<i.length;n++)r.add(i[n])}var u=!(typeof window>"u"||typeof window.document>"u"||typeof window.document.createElement>"u"),h=Object.prototype.hasOwnProperty,g=/^[:A-Z_a-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u02FF\u0370-\u037D\u037F-\u1FFF\u200C-\u200D\u2070-\u218F\u2C00-\u2FEF\u3001-\uD7FF\uF900-\uFDCF\uFDF0-\uFFFD][:A-Z_a-z\u00C0-\u00D6\u00D8-\u00F6\u00F8-\u02FF\u0370-\u037D\u037F-\u1FFF\u200C-\u200D\u2070-\u218F\u2C00-\u2FEF\u3001-\uD7FF\uF900-\uFDCF\uFDF0-\uFFFD\-.0-9\u00B7\u0300-\u036F\u203F-\u2040]*$/,v={},_={};function y(n){return h.call(_,n)?!0:h.call(v,n)?!1:g.test(n)?_[n]=!0:(v[n]=!0,!1)}function M(n,i,a,c){if(a!==null&&a.type===0)return!1;switch(typeof i){case"function":case"symbol":return!0;case"boolean":return c?!1:a!==null?!a.acceptsBooleans:(n=n.toLowerCase().slice(0,5),n!=="data-"&&n!=="aria-");default:return!1}}function E(n,i,a,c){if(i===null||typeof i>"u"||M(n,i,a,c))return!0;if(c)return!1;if(a!==null)switch(a.type){case 3:return!i;case 4:return i===!1;case 5:return isNaN(i);case 6:return isNaN(i)||1>i}return!1}function w(n,i,a,c,f,x,A){this.acceptsBooleans=i===2||i===3||i===4,this.attributeName=c,this.attributeNamespace=f,this.mustUseProperty=a,this.propertyName=n,this.type=i,this.sanitizeURL=x,this.removeEmptyString=A}var S={};"children dangerouslySetInnerHTML defaultValue defaultChecked innerHTML suppressContentEditableWarning suppressHydrationWarning style".split(" ").forEach(function(n){S[n]=new w(n,0,!1,n,null,!1,!1)}),[["acceptCharset","accept-charset"],["className","class"],["htmlFor","for"],["httpEquiv","http-equiv"]].forEach(function(n){var i=n[0];S[i]=new w(i,1,!1,n[1],null,!1,!1)}),["contentEditable","draggable","spellCheck","value"].forEach(function(n){S[n]=new w(n,2,!1,n.toLowerCase(),null,!1,!1)}),["autoReverse","externalResourcesRequired","focusable","preserveAlpha"].forEach(function(n){S[n]=new w(n,2,!1,n,null,!1,!1)}),"allowFullScreen async autoFocus autoPlay controls default defer disabled disablePictureInPicture disableRemotePlayback formNoValidate hidden loop noModule noValidate open playsInline readOnly required reversed scoped seamless itemScope".split(" ").forEach(function(n){S[n]=new w(n,3,!1,n.toLowerCase(),null,!1,!1)}),["checked","multiple","muted","selected"].forEach(function(n){S[n]=new w(n,3,!0,n,null,!1,!1)}),["capture","download"].forEach(function(n){S[n]=new w(n,4,!1,n,null,!1,!1)}),["cols","rows","size","span"].forEach(function(n){S[n]=new w(n,6,!1,n,null,!1,!1)}),["rowSpan","start"].forEach(function(n){S[n]=new w(n,5,!1,n.toLowerCase(),null,!1,!1)});var p=/[\-:]([a-z])/g;function N(n){return n[1].toUpperCase()}"accent-height alignment-baseline arabic-form baseline-shift cap-height clip-path clip-rule color-interpolation color-interpolation-filters color-profile color-rendering dominant-baseline enable-background fill-opacity fill-rule flood-color flood-opacity font-family font-size font-size-adjust font-stretch font-style font-variant font-weight glyph-name glyph-orientation-horizontal glyph-orientation-vertical horiz-adv-x horiz-origin-x image-rendering letter-spacing lighting-color marker-end marker-mid marker-start overline-position overline-thickness paint-order panose-1 pointer-events rendering-intent shape-rendering stop-color stop-opacity strikethrough-position strikethrough-thickness stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin stroke-miterlimit stroke-opacity stroke-width text-anchor text-decoration text-rendering underline-position underline-thickness unicode-bidi unicode-range units-per-em v-alphabetic v-hanging v-ideographic v-mathematical vector-effect vert-adv-y vert-origin-x vert-origin-y word-spacing writing-mode xmlns:xlink x-height".split(" ").forEach(function(n){var i=n.replace(p,N);S[i]=new w(i,1,!1,n,null,!1,!1)}),"xlink:actuate xlink:arcrole xlink:role xlink:show xlink:title xlink:type".split(" ").forEach(function(n){var i=n.replace(p,N);S[i]=new w(i,1,!1,n,"http://www.w3.org/1999/xlink",!1,!1)}),["xml:base","xml:lang","xml:space"].forEach(function(n){var i=n.replace(p,N);S[i]=new w(i,1,!1,n,"http://www.w3.org/XML/1998/namespace",!1,!1)}),["tabIndex","crossOrigin"].forEach(function(n){S[n]=new w(n,1,!1,n.toLowerCase(),null,!1,!1)}),S.xlinkHref=new w("xlinkHref",1,!1,"xlink:href","http://www.w3.org/1999/xlink",!0,!1),["src","href","action","formAction"].forEach(function(n){S[n]=new w(n,1,!1,n.toLowerCase(),null,!0,!0)});function C(n,i,a,c){var f=S.hasOwnProperty(i)?S[i]:null;(f!==null?f.type!==0:c||!(2<i.length)||i[0]!=="o"&&i[0]!=="O"||i[1]!=="n"&&i[1]!=="N")&&(E(i,a,f,c)&&(a=null),c||f===null?y(i)&&(a===null?n.removeAttribute(i):n.setAttribute(i,""+a)):f.mustUseProperty?n[f.propertyName]=a===null?f.type===3?!1:"":a:(i=f.attributeName,c=f.attributeNamespace,a===null?n.removeAttribute(i):(f=f.type,a=f===3||f===4&&a===!0?"":""+a,c?n.setAttributeNS(c,i,a):n.setAttribute(i,a))))}var T=s.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED,B=Symbol.for("react.element"),O=Symbol.for("react.portal"),I=Symbol.for("react.fragment"),U=Symbol.for("react.strict_mode"),P=Symbol.for("react.profiler"),b=Symbol.for("react.provider"),z=Symbol.for("react.context"),ee=Symbol.for("react.forward_ref"),q=Symbol.for("react.suspense"),le=Symbol.for("react.suspense_list"),he=Symbol.for("react.memo"),se=Symbol.for("react.lazy"),ue=Symbol.for("react.offscreen"),j=Symbol.iterator;function de(n){return n===null||typeof n!="object"?null:(n=j&&n[j]||n["@@iterator"],typeof n=="function"?n:null)}var oe=Object.assign,F;function re(n){if(F===void 0)try{throw Error()}catch(a){var i=a.stack.trim().match(/\n( *(at )?)/);F=i&&i[1]||""}return`
`+F+n}var Re=!1;function Z(n,i){if(!n||Re)return"";Re=!0;var a=Error.prepareStackTrace;Error.prepareStackTrace=void 0;try{if(i)if(i=function(){throw Error()},Object.defineProperty(i.prototype,"props",{set:function(){throw Error()}}),typeof Reflect=="object"&&Reflect.construct){try{Reflect.construct(i,[])}catch(te){var c=te}Reflect.construct(n,[],i)}else{try{i.call()}catch(te){c=te}n.call(i.prototype)}else{try{throw Error()}catch(te){c=te}n()}}catch(te){if(te&&c&&typeof te.stack=="string"){for(var f=te.stack.split(`
`),x=c.stack.split(`
`),A=f.length-1,k=x.length-1;1<=A&&0<=k&&f[A]!==x[k];)k--;for(;1<=A&&0<=k;A--,k--)if(f[A]!==x[k]){if(A!==1||k!==1)do if(A--,k--,0>k||f[A]!==x[k]){var H=`
`+f[A].replace(" at new "," at ");return n.displayName&&H.includes("<anonymous>")&&(H=H.replace("<anonymous>",n.displayName)),H}while(1<=A&&0<=k);break}}}finally{Re=!1,Error.prepareStackTrace=a}return(n=n?n.displayName||n.name:"")?re(n):""}function ce(n){switch(n.tag){case 5:return re(n.type);case 16:return re("Lazy");case 13:return re("Suspense");case 19:return re("SuspenseList");case 0:case 2:case 15:return n=Z(n.type,!1),n;case 11:return n=Z(n.type.render,!1),n;case 1:return n=Z(n.type,!0),n;default:return""}}function ge(n){if(n==null)return null;if(typeof n=="function")return n.displayName||n.name||null;if(typeof n=="string")return n;switch(n){case I:return"Fragment";case O:return"Portal";case P:return"Profiler";case U:return"StrictMode";case q:return"Suspense";case le:return"SuspenseList"}if(typeof n=="object")switch(n.$$typeof){case z:return(n.displayName||"Context")+".Consumer";case b:return(n._context.displayName||"Context")+".Provider";case ee:var i=n.render;return n=n.displayName,n||(n=i.displayName||i.name||"",n=n!==""?"ForwardRef("+n+")":"ForwardRef"),n;case he:return i=n.displayName||null,i!==null?i:ge(n.type)||"Memo";case se:i=n._payload,n=n._init;try{return ge(n(i))}catch{}}return null}function fe(n){var i=n.type;switch(n.tag){case 24:return"Cache";case 9:return(i.displayName||"Context")+".Consumer";case 10:return(i._context.displayName||"Context")+".Provider";case 18:return"DehydratedFragment";case 11:return n=i.render,n=n.displayName||n.name||"",i.displayName||(n!==""?"ForwardRef("+n+")":"ForwardRef");case 7:return"Fragment";case 5:return i;case 4:return"Portal";case 3:return"Root";case 6:return"Text";case 16:return ge(i);case 8:return i===U?"StrictMode":"Mode";case 22:return"Offscreen";case 12:return"Profiler";case 21:return"Scope";case 13:return"Suspense";case 19:return"SuspenseList";case 25:return"TracingMarker";case 1:case 0:case 17:case 2:case 14:case 15:if(typeof i=="function")return i.displayName||i.name||null;if(typeof i=="string")return i}return null}function Ae(n){switch(typeof n){case"boolean":case"number":case"string":case"undefined":return n;case"object":return n;default:return""}}function be(n){var i=n.type;return(n=n.nodeName)&&n.toLowerCase()==="input"&&(i==="checkbox"||i==="radio")}function We(n){var i=be(n)?"checked":"value",a=Object.getOwnPropertyDescriptor(n.constructor.prototype,i),c=""+n[i];if(!n.hasOwnProperty(i)&&typeof a<"u"&&typeof a.get=="function"&&typeof a.set=="function"){var f=a.get,x=a.set;return Object.defineProperty(n,i,{configurable:!0,get:function(){return f.call(this)},set:function(A){c=""+A,x.call(this,A)}}),Object.defineProperty(n,i,{enumerable:a.enumerable}),{getValue:function(){return c},setValue:function(A){c=""+A},stopTracking:function(){n._valueTracker=null,delete n[i]}}}}function wt(n){n._valueTracker||(n._valueTracker=We(n))}function gt(n){if(!n)return!1;var i=n._valueTracker;if(!i)return!0;var a=i.getValue(),c="";return n&&(c=be(n)?n.checked?"true":"false":n.value),n=c,n!==a?(i.setValue(n),!0):!1}function Lt(n){if(n=n||(typeof document<"u"?document:void 0),typeof n>"u")return null;try{return n.activeElement||n.body}catch{return n.body}}function X(n,i){var a=i.checked;return oe({},i,{defaultChecked:void 0,defaultValue:void 0,value:void 0,checked:a??n._wrapperState.initialChecked})}function qt(n,i){var a=i.defaultValue==null?"":i.defaultValue,c=i.checked!=null?i.checked:i.defaultChecked;a=Ae(i.value!=null?i.value:a),n._wrapperState={initialChecked:c,initialValue:a,controlled:i.type==="checkbox"||i.type==="radio"?i.checked!=null:i.value!=null}}function pt(n,i){i=i.checked,i!=null&&C(n,"checked",i,!1)}function ht(n,i){pt(n,i);var a=Ae(i.value),c=i.type;if(a!=null)c==="number"?(a===0&&n.value===""||n.value!=a)&&(n.value=""+a):n.value!==""+a&&(n.value=""+a);else if(c==="submit"||c==="reset"){n.removeAttribute("value");return}i.hasOwnProperty("value")?Dt(n,i.type,a):i.hasOwnProperty("defaultValue")&&Dt(n,i.type,Ae(i.defaultValue)),i.checked==null&&i.defaultChecked!=null&&(n.defaultChecked=!!i.defaultChecked)}function Je(n,i,a){if(i.hasOwnProperty("value")||i.hasOwnProperty("defaultValue")){var c=i.type;if(!(c!=="submit"&&c!=="reset"||i.value!==void 0&&i.value!==null))return;i=""+n._wrapperState.initialValue,a||i===n.value||(n.value=i),n.defaultValue=i}a=n.name,a!==""&&(n.name=""),n.defaultChecked=!!n._wrapperState.initialChecked,a!==""&&(n.name=a)}function Dt(n,i,a){(i!=="number"||Lt(n.ownerDocument)!==n)&&(a==null?n.defaultValue=""+n._wrapperState.initialValue:n.defaultValue!==""+a&&(n.defaultValue=""+a))}var Ze=Array.isArray;function D(n,i,a,c){if(n=n.options,i){i={};for(var f=0;f<a.length;f++)i["$"+a[f]]=!0;for(a=0;a<n.length;a++)f=i.hasOwnProperty("$"+n[a].value),n[a].selected!==f&&(n[a].selected=f),f&&c&&(n[a].defaultSelected=!0)}else{for(a=""+Ae(a),i=null,f=0;f<n.length;f++){if(n[f].value===a){n[f].selected=!0,c&&(n[f].defaultSelected=!0);return}i!==null||n[f].disabled||(i=n[f])}i!==null&&(i.selected=!0)}}function R(n,i){if(i.dangerouslySetInnerHTML!=null)throw Error(t(91));return oe({},i,{value:void 0,defaultValue:void 0,children:""+n._wrapperState.initialValue})}function Q(n,i){var a=i.value;if(a==null){if(a=i.children,i=i.defaultValue,a!=null){if(i!=null)throw Error(t(92));if(Ze(a)){if(1<a.length)throw Error(t(93));a=a[0]}i=a}i==null&&(i=""),a=i}n._wrapperState={initialValue:Ae(a)}}function xe(n,i){var a=Ae(i.value),c=Ae(i.defaultValue);a!=null&&(a=""+a,a!==n.value&&(n.value=a),i.defaultValue==null&&n.defaultValue!==a&&(n.defaultValue=a)),c!=null&&(n.defaultValue=""+c)}function _e(n){var i=n.textContent;i===n._wrapperState.initialValue&&i!==""&&i!==null&&(n.value=i)}function pe(n){switch(n){case"svg":return"http://www.w3.org/2000/svg";case"math":return"http://www.w3.org/1998/Math/MathML";default:return"http://www.w3.org/1999/xhtml"}}function Xe(n,i){return n==null||n==="http://www.w3.org/1999/xhtml"?pe(i):n==="http://www.w3.org/2000/svg"&&i==="foreignObject"?"http://www.w3.org/1999/xhtml":n}var Ne,Fe=(function(n){return typeof MSApp<"u"&&MSApp.execUnsafeLocalFunction?function(i,a,c,f){MSApp.execUnsafeLocalFunction(function(){return n(i,a,c,f)})}:n})(function(n,i){if(n.namespaceURI!=="http://www.w3.org/2000/svg"||"innerHTML"in n)n.innerHTML=i;else{for(Ne=Ne||document.createElement("div"),Ne.innerHTML="<svg>"+i.valueOf().toString()+"</svg>",i=Ne.firstChild;n.firstChild;)n.removeChild(n.firstChild);for(;i.firstChild;)n.appendChild(i.firstChild)}});function xt(n,i){if(i){var a=n.firstChild;if(a&&a===n.lastChild&&a.nodeType===3){a.nodeValue=i;return}}n.textContent=i}var Me={animationIterationCount:!0,aspectRatio:!0,borderImageOutset:!0,borderImageSlice:!0,borderImageWidth:!0,boxFlex:!0,boxFlexGroup:!0,boxOrdinalGroup:!0,columnCount:!0,columns:!0,flex:!0,flexGrow:!0,flexPositive:!0,flexShrink:!0,flexNegative:!0,flexOrder:!0,gridArea:!0,gridRow:!0,gridRowEnd:!0,gridRowSpan:!0,gridRowStart:!0,gridColumn:!0,gridColumnEnd:!0,gridColumnSpan:!0,gridColumnStart:!0,fontWeight:!0,lineClamp:!0,lineHeight:!0,opacity:!0,order:!0,orphans:!0,tabSize:!0,widows:!0,zIndex:!0,zoom:!0,fillOpacity:!0,floodOpacity:!0,stopOpacity:!0,strokeDasharray:!0,strokeDashoffset:!0,strokeMiterlimit:!0,strokeOpacity:!0,strokeWidth:!0},Be=["Webkit","ms","Moz","O"];Object.keys(Me).forEach(function(n){Be.forEach(function(i){i=i+n.charAt(0).toUpperCase()+n.substring(1),Me[i]=Me[n]})});function tt(n,i,a){return i==null||typeof i=="boolean"||i===""?"":a||typeof i!="number"||i===0||Me.hasOwnProperty(n)&&Me[n]?(""+i).trim():i+"px"}function it(n,i){n=n.style;for(var a in i)if(i.hasOwnProperty(a)){var c=a.indexOf("--")===0,f=tt(a,i[a],c);a==="float"&&(a="cssFloat"),c?n.setProperty(a,f):n[a]=f}}var He=oe({menuitem:!0},{area:!0,base:!0,br:!0,col:!0,embed:!0,hr:!0,img:!0,input:!0,keygen:!0,link:!0,meta:!0,param:!0,source:!0,track:!0,wbr:!0});function yt(n,i){if(i){if(He[n]&&(i.children!=null||i.dangerouslySetInnerHTML!=null))throw Error(t(137,n));if(i.dangerouslySetInnerHTML!=null){if(i.children!=null)throw Error(t(60));if(typeof i.dangerouslySetInnerHTML!="object"||!("__html"in i.dangerouslySetInnerHTML))throw Error(t(61))}if(i.style!=null&&typeof i.style!="object")throw Error(t(62))}}function lt(n,i){if(n.indexOf("-")===-1)return typeof i.is=="string";switch(n){case"annotation-xml":case"color-profile":case"font-face":case"font-face-src":case"font-face-uri":case"font-face-format":case"font-face-name":case"missing-glyph":return!1;default:return!0}}var Pt=null;function W(n){return n=n.target||n.srcElement||window,n.correspondingUseElement&&(n=n.correspondingUseElement),n.nodeType===3?n.parentNode:n}var Pe=null,ae=null,me=null;function Ue(n){if(n=Fo(n)){if(typeof Pe!="function")throw Error(t(280));var i=n.stateNode;i&&(i=Wa(i),Pe(n.stateNode,n.type,i))}}function Ie(n){ae?me?me.push(n):me=[n]:ae=n}function ct(){if(ae){var n=ae,i=me;if(me=ae=null,Ue(n),i)for(n=0;n<i.length;n++)Ue(i[n])}}function Ht(n,i){return n(i)}function rn(){}var bt=!1;function Un(n,i,a){if(bt)return n(i,a);bt=!0;try{return Ht(n,i,a)}finally{bt=!1,(ae!==null||me!==null)&&(rn(),ct())}}function Cn(n,i){var a=n.stateNode;if(a===null)return null;var c=Wa(a);if(c===null)return null;a=c[i];e:switch(i){case"onClick":case"onClickCapture":case"onDoubleClick":case"onDoubleClickCapture":case"onMouseDown":case"onMouseDownCapture":case"onMouseMove":case"onMouseMoveCapture":case"onMouseUp":case"onMouseUpCapture":case"onMouseEnter":(c=!c.disabled)||(n=n.type,c=!(n==="button"||n==="input"||n==="select"||n==="textarea")),n=!c;break e;default:n=!1}if(n)return null;if(a&&typeof a!="function")throw Error(t(231,i,typeof a));return a}var xs=!1;if(u)try{var sr={};Object.defineProperty(sr,"passive",{get:function(){xs=!0}}),window.addEventListener("test",sr,sr),window.removeEventListener("test",sr,sr)}catch{xs=!1}function Oi(n,i,a,c,f,x,A,k,H){var te=Array.prototype.slice.call(arguments,3);try{i.apply(a,te)}catch(ye){this.onError(ye)}}var ki=!1,zr=null,Br=!1,or=null,ba={onError:function(n){ki=!0,zr=n}};function vs(n,i,a,c,f,x,A,k,H){ki=!1,zr=null,Oi.apply(ba,arguments)}function Ta(n,i,a,c,f,x,A,k,H){if(vs.apply(this,arguments),ki){if(ki){var te=zr;ki=!1,zr=null}else throw Error(t(198));Br||(Br=!0,or=te)}}function bi(n){var i=n,a=n;if(n.alternate)for(;i.return;)i=i.return;else{n=i;do i=n,(i.flags&4098)!==0&&(a=i.return),n=i.return;while(n)}return i.tag===3?a:null}function Aa(n){if(n.tag===13){var i=n.memoizedState;if(i===null&&(n=n.alternate,n!==null&&(i=n.memoizedState)),i!==null)return i.dehydrated}return null}function Ca(n){if(bi(n)!==n)throw Error(t(188))}function Nc(n){var i=n.alternate;if(!i){if(i=bi(n),i===null)throw Error(t(188));return i!==n?null:n}for(var a=n,c=i;;){var f=a.return;if(f===null)break;var x=f.alternate;if(x===null){if(c=f.return,c!==null){a=c;continue}break}if(f.child===x.child){for(x=f.child;x;){if(x===a)return Ca(f),n;if(x===c)return Ca(f),i;x=x.sibling}throw Error(t(188))}if(a.return!==c.return)a=f,c=x;else{for(var A=!1,k=f.child;k;){if(k===a){A=!0,a=f,c=x;break}if(k===c){A=!0,c=f,a=x;break}k=k.sibling}if(!A){for(k=x.child;k;){if(k===a){A=!0,a=x,c=f;break}if(k===c){A=!0,c=x,a=f;break}k=k.sibling}if(!A)throw Error(t(189))}}if(a.alternate!==c)throw Error(t(190))}if(a.tag!==3)throw Error(t(188));return a.stateNode.current===a?n:i}function L(n){return n=Nc(n),n!==null?Y(n):null}function Y(n){if(n.tag===5||n.tag===6)return n;for(n=n.child;n!==null;){var i=Y(n);if(i!==null)return i;n=n.sibling}return null}var ne=e.unstable_scheduleCallback,ie=e.unstable_cancelCallback,$=e.unstable_shouldYield,Te=e.unstable_requestPaint,Ee=e.unstable_now,Ye=e.unstable_getCurrentPriorityLevel,Ve=e.unstable_ImmediatePriority,rt=e.unstable_UserBlockingPriority,at=e.unstable_NormalPriority,$e=e.unstable_LowPriority,Et=e.unstable_IdlePriority,Nt=null,Mt=null;function _n(n){if(Mt&&typeof Mt.onCommitFiberRoot=="function")try{Mt.onCommitFiberRoot(Nt,n,void 0,(n.current.flags&128)===128)}catch{}}var dt=Math.clz32?Math.clz32:Ct,Ke=Math.log,di=Math.LN2;function Ct(n){return n>>>=0,n===0?32:31-(Ke(n)/di|0)|0}var yn=64,hi=4194304;function sn(n){switch(n&-n){case 1:return 1;case 2:return 2;case 4:return 4;case 8:return 8;case 16:return 16;case 32:return 32;case 64:case 128:case 256:case 512:case 1024:case 2048:case 4096:case 8192:case 16384:case 32768:case 65536:case 131072:case 262144:case 524288:case 1048576:case 2097152:return n&4194240;case 4194304:case 8388608:case 16777216:case 33554432:case 67108864:return n&130023424;case 134217728:return 134217728;case 268435456:return 268435456;case 536870912:return 536870912;case 1073741824:return 1073741824;default:return n}}function Ti(n,i){var a=n.pendingLanes;if(a===0)return 0;var c=0,f=n.suspendedLanes,x=n.pingedLanes,A=a&268435455;if(A!==0){var k=A&~f;k!==0?c=sn(k):(x&=A,x!==0&&(c=sn(x)))}else A=a&~f,A!==0?c=sn(A):x!==0&&(c=sn(x));if(c===0)return 0;if(i!==0&&i!==c&&(i&f)===0&&(f=c&-c,x=i&-i,f>=x||f===16&&(x&4194240)!==0))return i;if((c&4)!==0&&(c|=a&16),i=n.entangledLanes,i!==0)for(n=n.entanglements,i&=c;0<i;)a=31-dt(i),f=1<<a,c|=n[a],i&=~f;return c}function Ft(n,i){switch(n){case 1:case 2:case 4:return i+250;case 8:case 16:case 32:case 64:case 128:case 256:case 512:case 1024:case 2048:case 4096:case 8192:case 16384:case 32768:case 65536:case 131072:case 262144:case 524288:case 1048576:case 2097152:return i+5e3;case 4194304:case 8388608:case 16777216:case 33554432:case 67108864:return-1;case 134217728:case 268435456:case 536870912:case 1073741824:return-1;default:return-1}}function Jn(n,i){for(var a=n.suspendedLanes,c=n.pingedLanes,f=n.expirationTimes,x=n.pendingLanes;0<x;){var A=31-dt(x),k=1<<A,H=f[A];H===-1?((k&a)===0||(k&c)!==0)&&(f[A]=Ft(k,i)):H<=i&&(n.expiredLanes|=k),x&=~k}}function Fi(n){return n=n.pendingLanes&-1073741825,n!==0?n:n&1073741824?1073741824:0}function Rn(){var n=yn;return yn<<=1,(yn&4194240)===0&&(yn=64),n}function Qn(n){for(var i=[],a=0;31>a;a++)i.push(n);return i}function On(n,i,a){n.pendingLanes|=i,i!==536870912&&(n.suspendedLanes=0,n.pingedLanes=0),n=n.eventTimes,i=31-dt(i),n[i]=a}function Ra(n,i){var a=n.pendingLanes&~i;n.pendingLanes=i,n.suspendedLanes=0,n.pingedLanes=0,n.expiredLanes&=i,n.mutableReadLanes&=i,n.entangledLanes&=i,i=n.entanglements;var c=n.eventTimes;for(n=n.expirationTimes;0<a;){var f=31-dt(a),x=1<<f;i[f]=0,c[f]=-1,n[f]=-1,a&=~x}}function Pc(n,i){var a=n.entangledLanes|=i;for(n=n.entanglements;a;){var c=31-dt(a),f=1<<c;f&i|n[c]&i&&(n[c]|=i),a&=~f}}var It=0;function cf(n){return n&=-n,1<n?4<n?(n&268435455)!==0?16:536870912:4:1}var uf,Lc,df,hf,ff,Dc=!1,Na=[],ar=null,lr=null,cr=null,Mo=new Map,Eo=new Map,ur=[],hx="mousedown mouseup touchcancel touchend touchstart auxclick dblclick pointercancel pointerdown pointerup dragend dragstart drop compositionend compositionstart keydown keypress keyup input textInput copy cut paste click change contextmenu reset submit".split(" ");function pf(n,i){switch(n){case"focusin":case"focusout":ar=null;break;case"dragenter":case"dragleave":lr=null;break;case"mouseover":case"mouseout":cr=null;break;case"pointerover":case"pointerout":Mo.delete(i.pointerId);break;case"gotpointercapture":case"lostpointercapture":Eo.delete(i.pointerId)}}function wo(n,i,a,c,f,x){return n===null||n.nativeEvent!==x?(n={blockedOn:i,domEventName:a,eventSystemFlags:c,nativeEvent:x,targetContainers:[f]},i!==null&&(i=Fo(i),i!==null&&Lc(i)),n):(n.eventSystemFlags|=c,i=n.targetContainers,f!==null&&i.indexOf(f)===-1&&i.push(f),n)}function fx(n,i,a,c,f){switch(i){case"focusin":return ar=wo(ar,n,i,a,c,f),!0;case"dragenter":return lr=wo(lr,n,i,a,c,f),!0;case"mouseover":return cr=wo(cr,n,i,a,c,f),!0;case"pointerover":var x=f.pointerId;return Mo.set(x,wo(Mo.get(x)||null,n,i,a,c,f)),!0;case"gotpointercapture":return x=f.pointerId,Eo.set(x,wo(Eo.get(x)||null,n,i,a,c,f)),!0}return!1}function mf(n){var i=Hr(n.target);if(i!==null){var a=bi(i);if(a!==null){if(i=a.tag,i===13){if(i=Aa(a),i!==null){n.blockedOn=i,ff(n.priority,function(){df(a)});return}}else if(i===3&&a.stateNode.current.memoizedState.isDehydrated){n.blockedOn=a.tag===3?a.stateNode.containerInfo:null;return}}}n.blockedOn=null}function Pa(n){if(n.blockedOn!==null)return!1;for(var i=n.targetContainers;0<i.length;){var a=Uc(n.domEventName,n.eventSystemFlags,i[0],n.nativeEvent);if(a===null){a=n.nativeEvent;var c=new a.constructor(a.type,a);Pt=c,a.target.dispatchEvent(c),Pt=null}else return i=Fo(a),i!==null&&Lc(i),n.blockedOn=a,!1;i.shift()}return!0}function gf(n,i,a){Pa(n)&&a.delete(i)}function px(){Dc=!1,ar!==null&&Pa(ar)&&(ar=null),lr!==null&&Pa(lr)&&(lr=null),cr!==null&&Pa(cr)&&(cr=null),Mo.forEach(gf),Eo.forEach(gf)}function bo(n,i){n.blockedOn===i&&(n.blockedOn=null,Dc||(Dc=!0,e.unstable_scheduleCallback(e.unstable_NormalPriority,px)))}function To(n){function i(f){return bo(f,n)}if(0<Na.length){bo(Na[0],n);for(var a=1;a<Na.length;a++){var c=Na[a];c.blockedOn===n&&(c.blockedOn=null)}}for(ar!==null&&bo(ar,n),lr!==null&&bo(lr,n),cr!==null&&bo(cr,n),Mo.forEach(i),Eo.forEach(i),a=0;a<ur.length;a++)c=ur[a],c.blockedOn===n&&(c.blockedOn=null);for(;0<ur.length&&(a=ur[0],a.blockedOn===null);)mf(a),a.blockedOn===null&&ur.shift()}var _s=T.ReactCurrentBatchConfig,La=!0;function mx(n,i,a,c){var f=It,x=_s.transition;_s.transition=null;try{It=1,Ic(n,i,a,c)}finally{It=f,_s.transition=x}}function gx(n,i,a,c){var f=It,x=_s.transition;_s.transition=null;try{It=4,Ic(n,i,a,c)}finally{It=f,_s.transition=x}}function Ic(n,i,a,c){if(La){var f=Uc(n,i,a,c);if(f===null)Jc(n,i,c,Da,a),pf(n,c);else if(fx(f,n,i,a,c))c.stopPropagation();else if(pf(n,c),i&4&&-1<hx.indexOf(n)){for(;f!==null;){var x=Fo(f);if(x!==null&&uf(x),x=Uc(n,i,a,c),x===null&&Jc(n,i,c,Da,a),x===f)break;f=x}f!==null&&c.stopPropagation()}else Jc(n,i,c,null,a)}}var Da=null;function Uc(n,i,a,c){if(Da=null,n=W(c),n=Hr(n),n!==null)if(i=bi(n),i===null)n=null;else if(a=i.tag,a===13){if(n=Aa(i),n!==null)return n;n=null}else if(a===3){if(i.stateNode.current.memoizedState.isDehydrated)return i.tag===3?i.stateNode.containerInfo:null;n=null}else i!==n&&(n=null);return Da=n,null}function xf(n){switch(n){case"cancel":case"click":case"close":case"contextmenu":case"copy":case"cut":case"auxclick":case"dblclick":case"dragend":case"dragstart":case"drop":case"focusin":case"focusout":case"input":case"invalid":case"keydown":case"keypress":case"keyup":case"mousedown":case"mouseup":case"paste":case"pause":case"play":case"pointercancel":case"pointerdown":case"pointerup":case"ratechange":case"reset":case"resize":case"seeked":case"submit":case"touchcancel":case"touchend":case"touchstart":case"volumechange":case"change":case"selectionchange":case"textInput":case"compositionstart":case"compositionend":case"compositionupdate":case"beforeblur":case"afterblur":case"beforeinput":case"blur":case"fullscreenchange":case"focus":case"hashchange":case"popstate":case"select":case"selectstart":return 1;case"drag":case"dragenter":case"dragexit":case"dragleave":case"dragover":case"mousemove":case"mouseout":case"mouseover":case"pointermove":case"pointerout":case"pointerover":case"scroll":case"toggle":case"touchmove":case"wheel":case"mouseenter":case"mouseleave":case"pointerenter":case"pointerleave":return 4;case"message":switch(Ye()){case Ve:return 1;case rt:return 4;case at:case $e:return 16;case Et:return 536870912;default:return 16}default:return 16}}var dr=null,Oc=null,Ia=null;function vf(){if(Ia)return Ia;var n,i=Oc,a=i.length,c,f="value"in dr?dr.value:dr.textContent,x=f.length;for(n=0;n<a&&i[n]===f[n];n++);var A=a-n;for(c=1;c<=A&&i[a-c]===f[x-c];c++);return Ia=f.slice(n,1<c?1-c:void 0)}function Ua(n){var i=n.keyCode;return"charCode"in n?(n=n.charCode,n===0&&i===13&&(n=13)):n=i,n===10&&(n=13),32<=n||n===13?n:0}function Oa(){return!0}function _f(){return!1}function Wn(n){function i(a,c,f,x,A){this._reactName=a,this._targetInst=f,this.type=c,this.nativeEvent=x,this.target=A,this.currentTarget=null;for(var k in n)n.hasOwnProperty(k)&&(a=n[k],this[k]=a?a(x):x[k]);return this.isDefaultPrevented=(x.defaultPrevented!=null?x.defaultPrevented:x.returnValue===!1)?Oa:_f,this.isPropagationStopped=_f,this}return oe(i.prototype,{preventDefault:function(){this.defaultPrevented=!0;var a=this.nativeEvent;a&&(a.preventDefault?a.preventDefault():typeof a.returnValue!="unknown"&&(a.returnValue=!1),this.isDefaultPrevented=Oa)},stopPropagation:function(){var a=this.nativeEvent;a&&(a.stopPropagation?a.stopPropagation():typeof a.cancelBubble!="unknown"&&(a.cancelBubble=!0),this.isPropagationStopped=Oa)},persist:function(){},isPersistent:Oa}),i}var ys={eventPhase:0,bubbles:0,cancelable:0,timeStamp:function(n){return n.timeStamp||Date.now()},defaultPrevented:0,isTrusted:0},kc=Wn(ys),Ao=oe({},ys,{view:0,detail:0}),xx=Wn(Ao),Fc,zc,Co,ka=oe({},Ao,{screenX:0,screenY:0,clientX:0,clientY:0,pageX:0,pageY:0,ctrlKey:0,shiftKey:0,altKey:0,metaKey:0,getModifierState:Hc,button:0,buttons:0,relatedTarget:function(n){return n.relatedTarget===void 0?n.fromElement===n.srcElement?n.toElement:n.fromElement:n.relatedTarget},movementX:function(n){return"movementX"in n?n.movementX:(n!==Co&&(Co&&n.type==="mousemove"?(Fc=n.screenX-Co.screenX,zc=n.screenY-Co.screenY):zc=Fc=0,Co=n),Fc)},movementY:function(n){return"movementY"in n?n.movementY:zc}}),yf=Wn(ka),vx=oe({},ka,{dataTransfer:0}),_x=Wn(vx),yx=oe({},Ao,{relatedTarget:0}),Bc=Wn(yx),Sx=oe({},ys,{animationName:0,elapsedTime:0,pseudoElement:0}),Mx=Wn(Sx),Ex=oe({},ys,{clipboardData:function(n){return"clipboardData"in n?n.clipboardData:window.clipboardData}}),wx=Wn(Ex),bx=oe({},ys,{data:0}),Sf=Wn(bx),Tx={Esc:"Escape",Spacebar:" ",Left:"ArrowLeft",Up:"ArrowUp",Right:"ArrowRight",Down:"ArrowDown",Del:"Delete",Win:"OS",Menu:"ContextMenu",Apps:"ContextMenu",Scroll:"ScrollLock",MozPrintableKey:"Unidentified"},Ax={8:"Backspace",9:"Tab",12:"Clear",13:"Enter",16:"Shift",17:"Control",18:"Alt",19:"Pause",20:"CapsLock",27:"Escape",32:" ",33:"PageUp",34:"PageDown",35:"End",36:"Home",37:"ArrowLeft",38:"ArrowUp",39:"ArrowRight",40:"ArrowDown",45:"Insert",46:"Delete",112:"F1",113:"F2",114:"F3",115:"F4",116:"F5",117:"F6",118:"F7",119:"F8",120:"F9",121:"F10",122:"F11",123:"F12",144:"NumLock",145:"ScrollLock",224:"Meta"},Cx={Alt:"altKey",Control:"ctrlKey",Meta:"metaKey",Shift:"shiftKey"};function Rx(n){var i=this.nativeEvent;return i.getModifierState?i.getModifierState(n):(n=Cx[n])?!!i[n]:!1}function Hc(){return Rx}var Nx=oe({},Ao,{key:function(n){if(n.key){var i=Tx[n.key]||n.key;if(i!=="Unidentified")return i}return n.type==="keypress"?(n=Ua(n),n===13?"Enter":String.fromCharCode(n)):n.type==="keydown"||n.type==="keyup"?Ax[n.keyCode]||"Unidentified":""},code:0,location:0,ctrlKey:0,shiftKey:0,altKey:0,metaKey:0,repeat:0,locale:0,getModifierState:Hc,charCode:function(n){return n.type==="keypress"?Ua(n):0},keyCode:function(n){return n.type==="keydown"||n.type==="keyup"?n.keyCode:0},which:function(n){return n.type==="keypress"?Ua(n):n.type==="keydown"||n.type==="keyup"?n.keyCode:0}}),Px=Wn(Nx),Lx=oe({},ka,{pointerId:0,width:0,height:0,pressure:0,tangentialPressure:0,tiltX:0,tiltY:0,twist:0,pointerType:0,isPrimary:0}),Mf=Wn(Lx),Dx=oe({},Ao,{touches:0,targetTouches:0,changedTouches:0,altKey:0,metaKey:0,ctrlKey:0,shiftKey:0,getModifierState:Hc}),Ix=Wn(Dx),Ux=oe({},ys,{propertyName:0,elapsedTime:0,pseudoElement:0}),Ox=Wn(Ux),kx=oe({},ka,{deltaX:function(n){return"deltaX"in n?n.deltaX:"wheelDeltaX"in n?-n.wheelDeltaX:0},deltaY:function(n){return"deltaY"in n?n.deltaY:"wheelDeltaY"in n?-n.wheelDeltaY:"wheelDelta"in n?-n.wheelDelta:0},deltaZ:0,deltaMode:0}),Fx=Wn(kx),zx=[9,13,27,32],jc=u&&"CompositionEvent"in window,Ro=null;u&&"documentMode"in document&&(Ro=document.documentMode);var Bx=u&&"TextEvent"in window&&!Ro,Ef=u&&(!jc||Ro&&8<Ro&&11>=Ro),wf=" ",bf=!1;function Tf(n,i){switch(n){case"keyup":return zx.indexOf(i.keyCode)!==-1;case"keydown":return i.keyCode!==229;case"keypress":case"mousedown":case"focusout":return!0;default:return!1}}function Af(n){return n=n.detail,typeof n=="object"&&"data"in n?n.data:null}var Ss=!1;function Hx(n,i){switch(n){case"compositionend":return Af(i);case"keypress":return i.which!==32?null:(bf=!0,wf);case"textInput":return n=i.data,n===wf&&bf?null:n;default:return null}}function jx(n,i){if(Ss)return n==="compositionend"||!jc&&Tf(n,i)?(n=vf(),Ia=Oc=dr=null,Ss=!1,n):null;switch(n){case"paste":return null;case"keypress":if(!(i.ctrlKey||i.altKey||i.metaKey)||i.ctrlKey&&i.altKey){if(i.char&&1<i.char.length)return i.char;if(i.which)return String.fromCharCode(i.which)}return null;case"compositionend":return Ef&&i.locale!=="ko"?null:i.data;default:return null}}var Vx={color:!0,date:!0,datetime:!0,"datetime-local":!0,email:!0,month:!0,number:!0,password:!0,range:!0,search:!0,tel:!0,text:!0,time:!0,url:!0,week:!0};function Cf(n){var i=n&&n.nodeName&&n.nodeName.toLowerCase();return i==="input"?!!Vx[n.type]:i==="textarea"}function Rf(n,i,a,c){Ie(c),i=ja(i,"onChange"),0<i.length&&(a=new kc("onChange","change",null,a,c),n.push({event:a,listeners:i}))}var No=null,Po=null;function Gx(n){Yf(n,0)}function Fa(n){var i=Ts(n);if(gt(i))return n}function Wx(n,i){if(n==="change")return i}var Nf=!1;if(u){var Vc;if(u){var Gc="oninput"in document;if(!Gc){var Pf=document.createElement("div");Pf.setAttribute("oninput","return;"),Gc=typeof Pf.oninput=="function"}Vc=Gc}else Vc=!1;Nf=Vc&&(!document.documentMode||9<document.documentMode)}function Lf(){No&&(No.detachEvent("onpropertychange",Df),Po=No=null)}function Df(n){if(n.propertyName==="value"&&Fa(Po)){var i=[];Rf(i,Po,n,W(n)),Un(Gx,i)}}function Xx(n,i,a){n==="focusin"?(Lf(),No=i,Po=a,No.attachEvent("onpropertychange",Df)):n==="focusout"&&Lf()}function Yx(n){if(n==="selectionchange"||n==="keyup"||n==="keydown")return Fa(Po)}function $x(n,i){if(n==="click")return Fa(i)}function qx(n,i){if(n==="input"||n==="change")return Fa(i)}function Kx(n,i){return n===i&&(n!==0||1/n===1/i)||n!==n&&i!==i}var fi=typeof Object.is=="function"?Object.is:Kx;function Lo(n,i){if(fi(n,i))return!0;if(typeof n!="object"||n===null||typeof i!="object"||i===null)return!1;var a=Object.keys(n),c=Object.keys(i);if(a.length!==c.length)return!1;for(c=0;c<a.length;c++){var f=a[c];if(!h.call(i,f)||!fi(n[f],i[f]))return!1}return!0}function If(n){for(;n&&n.firstChild;)n=n.firstChild;return n}function Uf(n,i){var a=If(n);n=0;for(var c;a;){if(a.nodeType===3){if(c=n+a.textContent.length,n<=i&&c>=i)return{node:a,offset:i-n};n=c}e:{for(;a;){if(a.nextSibling){a=a.nextSibling;break e}a=a.parentNode}a=void 0}a=If(a)}}function Of(n,i){return n&&i?n===i?!0:n&&n.nodeType===3?!1:i&&i.nodeType===3?Of(n,i.parentNode):"contains"in n?n.contains(i):n.compareDocumentPosition?!!(n.compareDocumentPosition(i)&16):!1:!1}function kf(){for(var n=window,i=Lt();i instanceof n.HTMLIFrameElement;){try{var a=typeof i.contentWindow.location.href=="string"}catch{a=!1}if(a)n=i.contentWindow;else break;i=Lt(n.document)}return i}function Wc(n){var i=n&&n.nodeName&&n.nodeName.toLowerCase();return i&&(i==="input"&&(n.type==="text"||n.type==="search"||n.type==="tel"||n.type==="url"||n.type==="password")||i==="textarea"||n.contentEditable==="true")}function Zx(n){var i=kf(),a=n.focusedElem,c=n.selectionRange;if(i!==a&&a&&a.ownerDocument&&Of(a.ownerDocument.documentElement,a)){if(c!==null&&Wc(a)){if(i=c.start,n=c.end,n===void 0&&(n=i),"selectionStart"in a)a.selectionStart=i,a.selectionEnd=Math.min(n,a.value.length);else if(n=(i=a.ownerDocument||document)&&i.defaultView||window,n.getSelection){n=n.getSelection();var f=a.textContent.length,x=Math.min(c.start,f);c=c.end===void 0?x:Math.min(c.end,f),!n.extend&&x>c&&(f=c,c=x,x=f),f=Uf(a,x);var A=Uf(a,c);f&&A&&(n.rangeCount!==1||n.anchorNode!==f.node||n.anchorOffset!==f.offset||n.focusNode!==A.node||n.focusOffset!==A.offset)&&(i=i.createRange(),i.setStart(f.node,f.offset),n.removeAllRanges(),x>c?(n.addRange(i),n.extend(A.node,A.offset)):(i.setEnd(A.node,A.offset),n.addRange(i)))}}for(i=[],n=a;n=n.parentNode;)n.nodeType===1&&i.push({element:n,left:n.scrollLeft,top:n.scrollTop});for(typeof a.focus=="function"&&a.focus(),a=0;a<i.length;a++)n=i[a],n.element.scrollLeft=n.left,n.element.scrollTop=n.top}}var Jx=u&&"documentMode"in document&&11>=document.documentMode,Ms=null,Xc=null,Do=null,Yc=!1;function Ff(n,i,a){var c=a.window===a?a.document:a.nodeType===9?a:a.ownerDocument;Yc||Ms==null||Ms!==Lt(c)||(c=Ms,"selectionStart"in c&&Wc(c)?c={start:c.selectionStart,end:c.selectionEnd}:(c=(c.ownerDocument&&c.ownerDocument.defaultView||window).getSelection(),c={anchorNode:c.anchorNode,anchorOffset:c.anchorOffset,focusNode:c.focusNode,focusOffset:c.focusOffset}),Do&&Lo(Do,c)||(Do=c,c=ja(Xc,"onSelect"),0<c.length&&(i=new kc("onSelect","select",null,i,a),n.push({event:i,listeners:c}),i.target=Ms)))}function za(n,i){var a={};return a[n.toLowerCase()]=i.toLowerCase(),a["Webkit"+n]="webkit"+i,a["Moz"+n]="moz"+i,a}var Es={animationend:za("Animation","AnimationEnd"),animationiteration:za("Animation","AnimationIteration"),animationstart:za("Animation","AnimationStart"),transitionend:za("Transition","TransitionEnd")},$c={},zf={};u&&(zf=document.createElement("div").style,"AnimationEvent"in window||(delete Es.animationend.animation,delete Es.animationiteration.animation,delete Es.animationstart.animation),"TransitionEvent"in window||delete Es.transitionend.transition);function Ba(n){if($c[n])return $c[n];if(!Es[n])return n;var i=Es[n],a;for(a in i)if(i.hasOwnProperty(a)&&a in zf)return $c[n]=i[a];return n}var Bf=Ba("animationend"),Hf=Ba("animationiteration"),jf=Ba("animationstart"),Vf=Ba("transitionend"),Gf=new Map,Wf="abort auxClick cancel canPlay canPlayThrough click close contextMenu copy cut drag dragEnd dragEnter dragExit dragLeave dragOver dragStart drop durationChange emptied encrypted ended error gotPointerCapture input invalid keyDown keyPress keyUp load loadedData loadedMetadata loadStart lostPointerCapture mouseDown mouseMove mouseOut mouseOver mouseUp paste pause play playing pointerCancel pointerDown pointerMove pointerOut pointerOver pointerUp progress rateChange reset resize seeked seeking stalled submit suspend timeUpdate touchCancel touchEnd touchStart volumeChange scroll toggle touchMove waiting wheel".split(" ");function hr(n,i){Gf.set(n,i),l(i,[n])}for(var qc=0;qc<Wf.length;qc++){var Kc=Wf[qc],Qx=Kc.toLowerCase(),ev=Kc[0].toUpperCase()+Kc.slice(1);hr(Qx,"on"+ev)}hr(Bf,"onAnimationEnd"),hr(Hf,"onAnimationIteration"),hr(jf,"onAnimationStart"),hr("dblclick","onDoubleClick"),hr("focusin","onFocus"),hr("focusout","onBlur"),hr(Vf,"onTransitionEnd"),d("onMouseEnter",["mouseout","mouseover"]),d("onMouseLeave",["mouseout","mouseover"]),d("onPointerEnter",["pointerout","pointerover"]),d("onPointerLeave",["pointerout","pointerover"]),l("onChange","change click focusin focusout input keydown keyup selectionchange".split(" ")),l("onSelect","focusout contextmenu dragend focusin keydown keyup mousedown mouseup selectionchange".split(" ")),l("onBeforeInput",["compositionend","keypress","textInput","paste"]),l("onCompositionEnd","compositionend focusout keydown keypress keyup mousedown".split(" ")),l("onCompositionStart","compositionstart focusout keydown keypress keyup mousedown".split(" ")),l("onCompositionUpdate","compositionupdate focusout keydown keypress keyup mousedown".split(" "));var Io="abort canplay canplaythrough durationchange emptied encrypted ended error loadeddata loadedmetadata loadstart pause play playing progress ratechange resize seeked seeking stalled suspend timeupdate volumechange waiting".split(" "),tv=new Set("cancel close invalid load scroll toggle".split(" ").concat(Io));function Xf(n,i,a){var c=n.type||"unknown-event";n.currentTarget=a,Ta(c,i,void 0,n),n.currentTarget=null}function Yf(n,i){i=(i&4)!==0;for(var a=0;a<n.length;a++){var c=n[a],f=c.event;c=c.listeners;e:{var x=void 0;if(i)for(var A=c.length-1;0<=A;A--){var k=c[A],H=k.instance,te=k.currentTarget;if(k=k.listener,H!==x&&f.isPropagationStopped())break e;Xf(f,k,te),x=H}else for(A=0;A<c.length;A++){if(k=c[A],H=k.instance,te=k.currentTarget,k=k.listener,H!==x&&f.isPropagationStopped())break e;Xf(f,k,te),x=H}}}if(Br)throw n=or,Br=!1,or=null,n}function jt(n,i){var a=i[ru];a===void 0&&(a=i[ru]=new Set);var c=n+"__bubble";a.has(c)||($f(i,n,2,!1),a.add(c))}function Zc(n,i,a){var c=0;i&&(c|=4),$f(a,n,c,i)}var Ha="_reactListening"+Math.random().toString(36).slice(2);function Uo(n){if(!n[Ha]){n[Ha]=!0,r.forEach(function(a){a!=="selectionchange"&&(tv.has(a)||Zc(a,!1,n),Zc(a,!0,n))});var i=n.nodeType===9?n:n.ownerDocument;i===null||i[Ha]||(i[Ha]=!0,Zc("selectionchange",!1,i))}}function $f(n,i,a,c){switch(xf(i)){case 1:var f=mx;break;case 4:f=gx;break;default:f=Ic}a=f.bind(null,i,a,n),f=void 0,!xs||i!=="touchstart"&&i!=="touchmove"&&i!=="wheel"||(f=!0),c?f!==void 0?n.addEventListener(i,a,{capture:!0,passive:f}):n.addEventListener(i,a,!0):f!==void 0?n.addEventListener(i,a,{passive:f}):n.addEventListener(i,a,!1)}function Jc(n,i,a,c,f){var x=c;if((i&1)===0&&(i&2)===0&&c!==null)e:for(;;){if(c===null)return;var A=c.tag;if(A===3||A===4){var k=c.stateNode.containerInfo;if(k===f||k.nodeType===8&&k.parentNode===f)break;if(A===4)for(A=c.return;A!==null;){var H=A.tag;if((H===3||H===4)&&(H=A.stateNode.containerInfo,H===f||H.nodeType===8&&H.parentNode===f))return;A=A.return}for(;k!==null;){if(A=Hr(k),A===null)return;if(H=A.tag,H===5||H===6){c=x=A;continue e}k=k.parentNode}}c=c.return}Un(function(){var te=x,ye=W(a),Se=[];e:{var ve=Gf.get(n);if(ve!==void 0){var ke=kc,je=n;switch(n){case"keypress":if(Ua(a)===0)break e;case"keydown":case"keyup":ke=Px;break;case"focusin":je="focus",ke=Bc;break;case"focusout":je="blur",ke=Bc;break;case"beforeblur":case"afterblur":ke=Bc;break;case"click":if(a.button===2)break e;case"auxclick":case"dblclick":case"mousedown":case"mousemove":case"mouseup":case"mouseout":case"mouseover":case"contextmenu":ke=yf;break;case"drag":case"dragend":case"dragenter":case"dragexit":case"dragleave":case"dragover":case"dragstart":case"drop":ke=_x;break;case"touchcancel":case"touchend":case"touchmove":case"touchstart":ke=Ix;break;case Bf:case Hf:case jf:ke=Mx;break;case Vf:ke=Ox;break;case"scroll":ke=xx;break;case"wheel":ke=Fx;break;case"copy":case"cut":case"paste":ke=wx;break;case"gotpointercapture":case"lostpointercapture":case"pointercancel":case"pointerdown":case"pointermove":case"pointerout":case"pointerover":case"pointerup":ke=Mf}var Ge=(i&4)!==0,Qt=!Ge&&n==="scroll",K=Ge?ve!==null?ve+"Capture":null:ve;Ge=[];for(var G=te,J;G!==null;){J=G;var we=J.stateNode;if(J.tag===5&&we!==null&&(J=we,K!==null&&(we=Cn(G,K),we!=null&&Ge.push(Oo(G,we,J)))),Qt)break;G=G.return}0<Ge.length&&(ve=new ke(ve,je,null,a,ye),Se.push({event:ve,listeners:Ge}))}}if((i&7)===0){e:{if(ve=n==="mouseover"||n==="pointerover",ke=n==="mouseout"||n==="pointerout",ve&&a!==Pt&&(je=a.relatedTarget||a.fromElement)&&(Hr(je)||je[zi]))break e;if((ke||ve)&&(ve=ye.window===ye?ye:(ve=ye.ownerDocument)?ve.defaultView||ve.parentWindow:window,ke?(je=a.relatedTarget||a.toElement,ke=te,je=je?Hr(je):null,je!==null&&(Qt=bi(je),je!==Qt||je.tag!==5&&je.tag!==6)&&(je=null)):(ke=null,je=te),ke!==je)){if(Ge=yf,we="onMouseLeave",K="onMouseEnter",G="mouse",(n==="pointerout"||n==="pointerover")&&(Ge=Mf,we="onPointerLeave",K="onPointerEnter",G="pointer"),Qt=ke==null?ve:Ts(ke),J=je==null?ve:Ts(je),ve=new Ge(we,G+"leave",ke,a,ye),ve.target=Qt,ve.relatedTarget=J,we=null,Hr(ye)===te&&(Ge=new Ge(K,G+"enter",je,a,ye),Ge.target=J,Ge.relatedTarget=Qt,we=Ge),Qt=we,ke&&je)t:{for(Ge=ke,K=je,G=0,J=Ge;J;J=ws(J))G++;for(J=0,we=K;we;we=ws(we))J++;for(;0<G-J;)Ge=ws(Ge),G--;for(;0<J-G;)K=ws(K),J--;for(;G--;){if(Ge===K||K!==null&&Ge===K.alternate)break t;Ge=ws(Ge),K=ws(K)}Ge=null}else Ge=null;ke!==null&&qf(Se,ve,ke,Ge,!1),je!==null&&Qt!==null&&qf(Se,Qt,je,Ge,!0)}}e:{if(ve=te?Ts(te):window,ke=ve.nodeName&&ve.nodeName.toLowerCase(),ke==="select"||ke==="input"&&ve.type==="file")var qe=Wx;else if(Cf(ve))if(Nf)qe=qx;else{qe=Yx;var Qe=Xx}else(ke=ve.nodeName)&&ke.toLowerCase()==="input"&&(ve.type==="checkbox"||ve.type==="radio")&&(qe=$x);if(qe&&(qe=qe(n,te))){Rf(Se,qe,a,ye);break e}Qe&&Qe(n,ve,te),n==="focusout"&&(Qe=ve._wrapperState)&&Qe.controlled&&ve.type==="number"&&Dt(ve,"number",ve.value)}switch(Qe=te?Ts(te):window,n){case"focusin":(Cf(Qe)||Qe.contentEditable==="true")&&(Ms=Qe,Xc=te,Do=null);break;case"focusout":Do=Xc=Ms=null;break;case"mousedown":Yc=!0;break;case"contextmenu":case"mouseup":case"dragend":Yc=!1,Ff(Se,a,ye);break;case"selectionchange":if(Jx)break;case"keydown":case"keyup":Ff(Se,a,ye)}var et;if(jc)e:{switch(n){case"compositionstart":var st="onCompositionStart";break e;case"compositionend":st="onCompositionEnd";break e;case"compositionupdate":st="onCompositionUpdate";break e}st=void 0}else Ss?Tf(n,a)&&(st="onCompositionEnd"):n==="keydown"&&a.keyCode===229&&(st="onCompositionStart");st&&(Ef&&a.locale!=="ko"&&(Ss||st!=="onCompositionStart"?st==="onCompositionEnd"&&Ss&&(et=vf()):(dr=ye,Oc="value"in dr?dr.value:dr.textContent,Ss=!0)),Qe=ja(te,st),0<Qe.length&&(st=new Sf(st,n,null,a,ye),Se.push({event:st,listeners:Qe}),et?st.data=et:(et=Af(a),et!==null&&(st.data=et)))),(et=Bx?Hx(n,a):jx(n,a))&&(te=ja(te,"onBeforeInput"),0<te.length&&(ye=new Sf("onBeforeInput","beforeinput",null,a,ye),Se.push({event:ye,listeners:te}),ye.data=et))}Yf(Se,i)})}function Oo(n,i,a){return{instance:n,listener:i,currentTarget:a}}function ja(n,i){for(var a=i+"Capture",c=[];n!==null;){var f=n,x=f.stateNode;f.tag===5&&x!==null&&(f=x,x=Cn(n,a),x!=null&&c.unshift(Oo(n,x,f)),x=Cn(n,i),x!=null&&c.push(Oo(n,x,f))),n=n.return}return c}function ws(n){if(n===null)return null;do n=n.return;while(n&&n.tag!==5);return n||null}function qf(n,i,a,c,f){for(var x=i._reactName,A=[];a!==null&&a!==c;){var k=a,H=k.alternate,te=k.stateNode;if(H!==null&&H===c)break;k.tag===5&&te!==null&&(k=te,f?(H=Cn(a,x),H!=null&&A.unshift(Oo(a,H,k))):f||(H=Cn(a,x),H!=null&&A.push(Oo(a,H,k)))),a=a.return}A.length!==0&&n.push({event:i,listeners:A})}var nv=/\r\n?/g,iv=/\u0000|\uFFFD/g;function Kf(n){return(typeof n=="string"?n:""+n).replace(nv,`
`).replace(iv,"")}function Va(n,i,a){if(i=Kf(i),Kf(n)!==i&&a)throw Error(t(425))}function Ga(){}var Qc=null,eu=null;function tu(n,i){return n==="textarea"||n==="noscript"||typeof i.children=="string"||typeof i.children=="number"||typeof i.dangerouslySetInnerHTML=="object"&&i.dangerouslySetInnerHTML!==null&&i.dangerouslySetInnerHTML.__html!=null}var nu=typeof setTimeout=="function"?setTimeout:void 0,rv=typeof clearTimeout=="function"?clearTimeout:void 0,Zf=typeof Promise=="function"?Promise:void 0,sv=typeof queueMicrotask=="function"?queueMicrotask:typeof Zf<"u"?function(n){return Zf.resolve(null).then(n).catch(ov)}:nu;function ov(n){setTimeout(function(){throw n})}function iu(n,i){var a=i,c=0;do{var f=a.nextSibling;if(n.removeChild(a),f&&f.nodeType===8)if(a=f.data,a==="/$"){if(c===0){n.removeChild(f),To(i);return}c--}else a!=="$"&&a!=="$?"&&a!=="$!"||c++;a=f}while(a);To(i)}function fr(n){for(;n!=null;n=n.nextSibling){var i=n.nodeType;if(i===1||i===3)break;if(i===8){if(i=n.data,i==="$"||i==="$!"||i==="$?")break;if(i==="/$")return null}}return n}function Jf(n){n=n.previousSibling;for(var i=0;n;){if(n.nodeType===8){var a=n.data;if(a==="$"||a==="$!"||a==="$?"){if(i===0)return n;i--}else a==="/$"&&i++}n=n.previousSibling}return null}var bs=Math.random().toString(36).slice(2),Ai="__reactFiber$"+bs,ko="__reactProps$"+bs,zi="__reactContainer$"+bs,ru="__reactEvents$"+bs,av="__reactListeners$"+bs,lv="__reactHandles$"+bs;function Hr(n){var i=n[Ai];if(i)return i;for(var a=n.parentNode;a;){if(i=a[zi]||a[Ai]){if(a=i.alternate,i.child!==null||a!==null&&a.child!==null)for(n=Jf(n);n!==null;){if(a=n[Ai])return a;n=Jf(n)}return i}n=a,a=n.parentNode}return null}function Fo(n){return n=n[Ai]||n[zi],!n||n.tag!==5&&n.tag!==6&&n.tag!==13&&n.tag!==3?null:n}function Ts(n){if(n.tag===5||n.tag===6)return n.stateNode;throw Error(t(33))}function Wa(n){return n[ko]||null}var su=[],As=-1;function pr(n){return{current:n}}function Vt(n){0>As||(n.current=su[As],su[As]=null,As--)}function zt(n,i){As++,su[As]=n.current,n.current=i}var mr={},Sn=pr(mr),kn=pr(!1),jr=mr;function Cs(n,i){var a=n.type.contextTypes;if(!a)return mr;var c=n.stateNode;if(c&&c.__reactInternalMemoizedUnmaskedChildContext===i)return c.__reactInternalMemoizedMaskedChildContext;var f={},x;for(x in a)f[x]=i[x];return c&&(n=n.stateNode,n.__reactInternalMemoizedUnmaskedChildContext=i,n.__reactInternalMemoizedMaskedChildContext=f),f}function Fn(n){return n=n.childContextTypes,n!=null}function Xa(){Vt(kn),Vt(Sn)}function Qf(n,i,a){if(Sn.current!==mr)throw Error(t(168));zt(Sn,i),zt(kn,a)}function ep(n,i,a){var c=n.stateNode;if(i=i.childContextTypes,typeof c.getChildContext!="function")return a;c=c.getChildContext();for(var f in c)if(!(f in i))throw Error(t(108,fe(n)||"Unknown",f));return oe({},a,c)}function Ya(n){return n=(n=n.stateNode)&&n.__reactInternalMemoizedMergedChildContext||mr,jr=Sn.current,zt(Sn,n),zt(kn,kn.current),!0}function tp(n,i,a){var c=n.stateNode;if(!c)throw Error(t(169));a?(n=ep(n,i,jr),c.__reactInternalMemoizedMergedChildContext=n,Vt(kn),Vt(Sn),zt(Sn,n)):Vt(kn),zt(kn,a)}var Bi=null,$a=!1,ou=!1;function np(n){Bi===null?Bi=[n]:Bi.push(n)}function cv(n){$a=!0,np(n)}function gr(){if(!ou&&Bi!==null){ou=!0;var n=0,i=It;try{var a=Bi;for(It=1;n<a.length;n++){var c=a[n];do c=c(!0);while(c!==null)}Bi=null,$a=!1}catch(f){throw Bi!==null&&(Bi=Bi.slice(n+1)),ne(Ve,gr),f}finally{It=i,ou=!1}}return null}var Rs=[],Ns=0,qa=null,Ka=0,ei=[],ti=0,Vr=null,Hi=1,ji="";function Gr(n,i){Rs[Ns++]=Ka,Rs[Ns++]=qa,qa=n,Ka=i}function ip(n,i,a){ei[ti++]=Hi,ei[ti++]=ji,ei[ti++]=Vr,Vr=n;var c=Hi;n=ji;var f=32-dt(c)-1;c&=~(1<<f),a+=1;var x=32-dt(i)+f;if(30<x){var A=f-f%5;x=(c&(1<<A)-1).toString(32),c>>=A,f-=A,Hi=1<<32-dt(i)+f|a<<f|c,ji=x+n}else Hi=1<<x|a<<f|c,ji=n}function au(n){n.return!==null&&(Gr(n,1),ip(n,1,0))}function lu(n){for(;n===qa;)qa=Rs[--Ns],Rs[Ns]=null,Ka=Rs[--Ns],Rs[Ns]=null;for(;n===Vr;)Vr=ei[--ti],ei[ti]=null,ji=ei[--ti],ei[ti]=null,Hi=ei[--ti],ei[ti]=null}var Xn=null,Yn=null,Wt=!1,pi=null;function rp(n,i){var a=si(5,null,null,0);a.elementType="DELETED",a.stateNode=i,a.return=n,i=n.deletions,i===null?(n.deletions=[a],n.flags|=16):i.push(a)}function sp(n,i){switch(n.tag){case 5:var a=n.type;return i=i.nodeType!==1||a.toLowerCase()!==i.nodeName.toLowerCase()?null:i,i!==null?(n.stateNode=i,Xn=n,Yn=fr(i.firstChild),!0):!1;case 6:return i=n.pendingProps===""||i.nodeType!==3?null:i,i!==null?(n.stateNode=i,Xn=n,Yn=null,!0):!1;case 13:return i=i.nodeType!==8?null:i,i!==null?(a=Vr!==null?{id:Hi,overflow:ji}:null,n.memoizedState={dehydrated:i,treeContext:a,retryLane:1073741824},a=si(18,null,null,0),a.stateNode=i,a.return=n,n.child=a,Xn=n,Yn=null,!0):!1;default:return!1}}function cu(n){return(n.mode&1)!==0&&(n.flags&128)===0}function uu(n){if(Wt){var i=Yn;if(i){var a=i;if(!sp(n,i)){if(cu(n))throw Error(t(418));i=fr(a.nextSibling);var c=Xn;i&&sp(n,i)?rp(c,a):(n.flags=n.flags&-4097|2,Wt=!1,Xn=n)}}else{if(cu(n))throw Error(t(418));n.flags=n.flags&-4097|2,Wt=!1,Xn=n}}}function op(n){for(n=n.return;n!==null&&n.tag!==5&&n.tag!==3&&n.tag!==13;)n=n.return;Xn=n}function Za(n){if(n!==Xn)return!1;if(!Wt)return op(n),Wt=!0,!1;var i;if((i=n.tag!==3)&&!(i=n.tag!==5)&&(i=n.type,i=i!=="head"&&i!=="body"&&!tu(n.type,n.memoizedProps)),i&&(i=Yn)){if(cu(n))throw ap(),Error(t(418));for(;i;)rp(n,i),i=fr(i.nextSibling)}if(op(n),n.tag===13){if(n=n.memoizedState,n=n!==null?n.dehydrated:null,!n)throw Error(t(317));e:{for(n=n.nextSibling,i=0;n;){if(n.nodeType===8){var a=n.data;if(a==="/$"){if(i===0){Yn=fr(n.nextSibling);break e}i--}else a!=="$"&&a!=="$!"&&a!=="$?"||i++}n=n.nextSibling}Yn=null}}else Yn=Xn?fr(n.stateNode.nextSibling):null;return!0}function ap(){for(var n=Yn;n;)n=fr(n.nextSibling)}function Ps(){Yn=Xn=null,Wt=!1}function du(n){pi===null?pi=[n]:pi.push(n)}var uv=T.ReactCurrentBatchConfig;function zo(n,i,a){if(n=a.ref,n!==null&&typeof n!="function"&&typeof n!="object"){if(a._owner){if(a=a._owner,a){if(a.tag!==1)throw Error(t(309));var c=a.stateNode}if(!c)throw Error(t(147,n));var f=c,x=""+n;return i!==null&&i.ref!==null&&typeof i.ref=="function"&&i.ref._stringRef===x?i.ref:(i=function(A){var k=f.refs;A===null?delete k[x]:k[x]=A},i._stringRef=x,i)}if(typeof n!="string")throw Error(t(284));if(!a._owner)throw Error(t(290,n))}return n}function Ja(n,i){throw n=Object.prototype.toString.call(i),Error(t(31,n==="[object Object]"?"object with keys {"+Object.keys(i).join(", ")+"}":n))}function lp(n){var i=n._init;return i(n._payload)}function cp(n){function i(K,G){if(n){var J=K.deletions;J===null?(K.deletions=[G],K.flags|=16):J.push(G)}}function a(K,G){if(!n)return null;for(;G!==null;)i(K,G),G=G.sibling;return null}function c(K,G){for(K=new Map;G!==null;)G.key!==null?K.set(G.key,G):K.set(G.index,G),G=G.sibling;return K}function f(K,G){return K=wr(K,G),K.index=0,K.sibling=null,K}function x(K,G,J){return K.index=J,n?(J=K.alternate,J!==null?(J=J.index,J<G?(K.flags|=2,G):J):(K.flags|=2,G)):(K.flags|=1048576,G)}function A(K){return n&&K.alternate===null&&(K.flags|=2),K}function k(K,G,J,we){return G===null||G.tag!==6?(G=nd(J,K.mode,we),G.return=K,G):(G=f(G,J),G.return=K,G)}function H(K,G,J,we){var qe=J.type;return qe===I?ye(K,G,J.props.children,we,J.key):G!==null&&(G.elementType===qe||typeof qe=="object"&&qe!==null&&qe.$$typeof===se&&lp(qe)===G.type)?(we=f(G,J.props),we.ref=zo(K,G,J),we.return=K,we):(we=Ml(J.type,J.key,J.props,null,K.mode,we),we.ref=zo(K,G,J),we.return=K,we)}function te(K,G,J,we){return G===null||G.tag!==4||G.stateNode.containerInfo!==J.containerInfo||G.stateNode.implementation!==J.implementation?(G=id(J,K.mode,we),G.return=K,G):(G=f(G,J.children||[]),G.return=K,G)}function ye(K,G,J,we,qe){return G===null||G.tag!==7?(G=Jr(J,K.mode,we,qe),G.return=K,G):(G=f(G,J),G.return=K,G)}function Se(K,G,J){if(typeof G=="string"&&G!==""||typeof G=="number")return G=nd(""+G,K.mode,J),G.return=K,G;if(typeof G=="object"&&G!==null){switch(G.$$typeof){case B:return J=Ml(G.type,G.key,G.props,null,K.mode,J),J.ref=zo(K,null,G),J.return=K,J;case O:return G=id(G,K.mode,J),G.return=K,G;case se:var we=G._init;return Se(K,we(G._payload),J)}if(Ze(G)||de(G))return G=Jr(G,K.mode,J,null),G.return=K,G;Ja(K,G)}return null}function ve(K,G,J,we){var qe=G!==null?G.key:null;if(typeof J=="string"&&J!==""||typeof J=="number")return qe!==null?null:k(K,G,""+J,we);if(typeof J=="object"&&J!==null){switch(J.$$typeof){case B:return J.key===qe?H(K,G,J,we):null;case O:return J.key===qe?te(K,G,J,we):null;case se:return qe=J._init,ve(K,G,qe(J._payload),we)}if(Ze(J)||de(J))return qe!==null?null:ye(K,G,J,we,null);Ja(K,J)}return null}function ke(K,G,J,we,qe){if(typeof we=="string"&&we!==""||typeof we=="number")return K=K.get(J)||null,k(G,K,""+we,qe);if(typeof we=="object"&&we!==null){switch(we.$$typeof){case B:return K=K.get(we.key===null?J:we.key)||null,H(G,K,we,qe);case O:return K=K.get(we.key===null?J:we.key)||null,te(G,K,we,qe);case se:var Qe=we._init;return ke(K,G,J,Qe(we._payload),qe)}if(Ze(we)||de(we))return K=K.get(J)||null,ye(G,K,we,qe,null);Ja(G,we)}return null}function je(K,G,J,we){for(var qe=null,Qe=null,et=G,st=G=0,pn=null;et!==null&&st<J.length;st++){et.index>st?(pn=et,et=null):pn=et.sibling;var Rt=ve(K,et,J[st],we);if(Rt===null){et===null&&(et=pn);break}n&&et&&Rt.alternate===null&&i(K,et),G=x(Rt,G,st),Qe===null?qe=Rt:Qe.sibling=Rt,Qe=Rt,et=pn}if(st===J.length)return a(K,et),Wt&&Gr(K,st),qe;if(et===null){for(;st<J.length;st++)et=Se(K,J[st],we),et!==null&&(G=x(et,G,st),Qe===null?qe=et:Qe.sibling=et,Qe=et);return Wt&&Gr(K,st),qe}for(et=c(K,et);st<J.length;st++)pn=ke(et,K,st,J[st],we),pn!==null&&(n&&pn.alternate!==null&&et.delete(pn.key===null?st:pn.key),G=x(pn,G,st),Qe===null?qe=pn:Qe.sibling=pn,Qe=pn);return n&&et.forEach(function(br){return i(K,br)}),Wt&&Gr(K,st),qe}function Ge(K,G,J,we){var qe=de(J);if(typeof qe!="function")throw Error(t(150));if(J=qe.call(J),J==null)throw Error(t(151));for(var Qe=qe=null,et=G,st=G=0,pn=null,Rt=J.next();et!==null&&!Rt.done;st++,Rt=J.next()){et.index>st?(pn=et,et=null):pn=et.sibling;var br=ve(K,et,Rt.value,we);if(br===null){et===null&&(et=pn);break}n&&et&&br.alternate===null&&i(K,et),G=x(br,G,st),Qe===null?qe=br:Qe.sibling=br,Qe=br,et=pn}if(Rt.done)return a(K,et),Wt&&Gr(K,st),qe;if(et===null){for(;!Rt.done;st++,Rt=J.next())Rt=Se(K,Rt.value,we),Rt!==null&&(G=x(Rt,G,st),Qe===null?qe=Rt:Qe.sibling=Rt,Qe=Rt);return Wt&&Gr(K,st),qe}for(et=c(K,et);!Rt.done;st++,Rt=J.next())Rt=ke(et,K,st,Rt.value,we),Rt!==null&&(n&&Rt.alternate!==null&&et.delete(Rt.key===null?st:Rt.key),G=x(Rt,G,st),Qe===null?qe=Rt:Qe.sibling=Rt,Qe=Rt);return n&&et.forEach(function(Vv){return i(K,Vv)}),Wt&&Gr(K,st),qe}function Qt(K,G,J,we){if(typeof J=="object"&&J!==null&&J.type===I&&J.key===null&&(J=J.props.children),typeof J=="object"&&J!==null){switch(J.$$typeof){case B:e:{for(var qe=J.key,Qe=G;Qe!==null;){if(Qe.key===qe){if(qe=J.type,qe===I){if(Qe.tag===7){a(K,Qe.sibling),G=f(Qe,J.props.children),G.return=K,K=G;break e}}else if(Qe.elementType===qe||typeof qe=="object"&&qe!==null&&qe.$$typeof===se&&lp(qe)===Qe.type){a(K,Qe.sibling),G=f(Qe,J.props),G.ref=zo(K,Qe,J),G.return=K,K=G;break e}a(K,Qe);break}else i(K,Qe);Qe=Qe.sibling}J.type===I?(G=Jr(J.props.children,K.mode,we,J.key),G.return=K,K=G):(we=Ml(J.type,J.key,J.props,null,K.mode,we),we.ref=zo(K,G,J),we.return=K,K=we)}return A(K);case O:e:{for(Qe=J.key;G!==null;){if(G.key===Qe)if(G.tag===4&&G.stateNode.containerInfo===J.containerInfo&&G.stateNode.implementation===J.implementation){a(K,G.sibling),G=f(G,J.children||[]),G.return=K,K=G;break e}else{a(K,G);break}else i(K,G);G=G.sibling}G=id(J,K.mode,we),G.return=K,K=G}return A(K);case se:return Qe=J._init,Qt(K,G,Qe(J._payload),we)}if(Ze(J))return je(K,G,J,we);if(de(J))return Ge(K,G,J,we);Ja(K,J)}return typeof J=="string"&&J!==""||typeof J=="number"?(J=""+J,G!==null&&G.tag===6?(a(K,G.sibling),G=f(G,J),G.return=K,K=G):(a(K,G),G=nd(J,K.mode,we),G.return=K,K=G),A(K)):a(K,G)}return Qt}var Ls=cp(!0),up=cp(!1),Qa=pr(null),el=null,Ds=null,hu=null;function fu(){hu=Ds=el=null}function pu(n){var i=Qa.current;Vt(Qa),n._currentValue=i}function mu(n,i,a){for(;n!==null;){var c=n.alternate;if((n.childLanes&i)!==i?(n.childLanes|=i,c!==null&&(c.childLanes|=i)):c!==null&&(c.childLanes&i)!==i&&(c.childLanes|=i),n===a)break;n=n.return}}function Is(n,i){el=n,hu=Ds=null,n=n.dependencies,n!==null&&n.firstContext!==null&&((n.lanes&i)!==0&&(zn=!0),n.firstContext=null)}function ni(n){var i=n._currentValue;if(hu!==n)if(n={context:n,memoizedValue:i,next:null},Ds===null){if(el===null)throw Error(t(308));Ds=n,el.dependencies={lanes:0,firstContext:n}}else Ds=Ds.next=n;return i}var Wr=null;function gu(n){Wr===null?Wr=[n]:Wr.push(n)}function dp(n,i,a,c){var f=i.interleaved;return f===null?(a.next=a,gu(i)):(a.next=f.next,f.next=a),i.interleaved=a,Vi(n,c)}function Vi(n,i){n.lanes|=i;var a=n.alternate;for(a!==null&&(a.lanes|=i),a=n,n=n.return;n!==null;)n.childLanes|=i,a=n.alternate,a!==null&&(a.childLanes|=i),a=n,n=n.return;return a.tag===3?a.stateNode:null}var xr=!1;function xu(n){n.updateQueue={baseState:n.memoizedState,firstBaseUpdate:null,lastBaseUpdate:null,shared:{pending:null,interleaved:null,lanes:0},effects:null}}function hp(n,i){n=n.updateQueue,i.updateQueue===n&&(i.updateQueue={baseState:n.baseState,firstBaseUpdate:n.firstBaseUpdate,lastBaseUpdate:n.lastBaseUpdate,shared:n.shared,effects:n.effects})}function Gi(n,i){return{eventTime:n,lane:i,tag:0,payload:null,callback:null,next:null}}function vr(n,i,a){var c=n.updateQueue;if(c===null)return null;if(c=c.shared,(Tt&2)!==0){var f=c.pending;return f===null?i.next=i:(i.next=f.next,f.next=i),c.pending=i,Vi(n,a)}return f=c.interleaved,f===null?(i.next=i,gu(c)):(i.next=f.next,f.next=i),c.interleaved=i,Vi(n,a)}function tl(n,i,a){if(i=i.updateQueue,i!==null&&(i=i.shared,(a&4194240)!==0)){var c=i.lanes;c&=n.pendingLanes,a|=c,i.lanes=a,Pc(n,a)}}function fp(n,i){var a=n.updateQueue,c=n.alternate;if(c!==null&&(c=c.updateQueue,a===c)){var f=null,x=null;if(a=a.firstBaseUpdate,a!==null){do{var A={eventTime:a.eventTime,lane:a.lane,tag:a.tag,payload:a.payload,callback:a.callback,next:null};x===null?f=x=A:x=x.next=A,a=a.next}while(a!==null);x===null?f=x=i:x=x.next=i}else f=x=i;a={baseState:c.baseState,firstBaseUpdate:f,lastBaseUpdate:x,shared:c.shared,effects:c.effects},n.updateQueue=a;return}n=a.lastBaseUpdate,n===null?a.firstBaseUpdate=i:n.next=i,a.lastBaseUpdate=i}function nl(n,i,a,c){var f=n.updateQueue;xr=!1;var x=f.firstBaseUpdate,A=f.lastBaseUpdate,k=f.shared.pending;if(k!==null){f.shared.pending=null;var H=k,te=H.next;H.next=null,A===null?x=te:A.next=te,A=H;var ye=n.alternate;ye!==null&&(ye=ye.updateQueue,k=ye.lastBaseUpdate,k!==A&&(k===null?ye.firstBaseUpdate=te:k.next=te,ye.lastBaseUpdate=H))}if(x!==null){var Se=f.baseState;A=0,ye=te=H=null,k=x;do{var ve=k.lane,ke=k.eventTime;if((c&ve)===ve){ye!==null&&(ye=ye.next={eventTime:ke,lane:0,tag:k.tag,payload:k.payload,callback:k.callback,next:null});e:{var je=n,Ge=k;switch(ve=i,ke=a,Ge.tag){case 1:if(je=Ge.payload,typeof je=="function"){Se=je.call(ke,Se,ve);break e}Se=je;break e;case 3:je.flags=je.flags&-65537|128;case 0:if(je=Ge.payload,ve=typeof je=="function"?je.call(ke,Se,ve):je,ve==null)break e;Se=oe({},Se,ve);break e;case 2:xr=!0}}k.callback!==null&&k.lane!==0&&(n.flags|=64,ve=f.effects,ve===null?f.effects=[k]:ve.push(k))}else ke={eventTime:ke,lane:ve,tag:k.tag,payload:k.payload,callback:k.callback,next:null},ye===null?(te=ye=ke,H=Se):ye=ye.next=ke,A|=ve;if(k=k.next,k===null){if(k=f.shared.pending,k===null)break;ve=k,k=ve.next,ve.next=null,f.lastBaseUpdate=ve,f.shared.pending=null}}while(!0);if(ye===null&&(H=Se),f.baseState=H,f.firstBaseUpdate=te,f.lastBaseUpdate=ye,i=f.shared.interleaved,i!==null){f=i;do A|=f.lane,f=f.next;while(f!==i)}else x===null&&(f.shared.lanes=0);$r|=A,n.lanes=A,n.memoizedState=Se}}function pp(n,i,a){if(n=i.effects,i.effects=null,n!==null)for(i=0;i<n.length;i++){var c=n[i],f=c.callback;if(f!==null){if(c.callback=null,c=a,typeof f!="function")throw Error(t(191,f));f.call(c)}}}var Bo={},Ci=pr(Bo),Ho=pr(Bo),jo=pr(Bo);function Xr(n){if(n===Bo)throw Error(t(174));return n}function vu(n,i){switch(zt(jo,i),zt(Ho,n),zt(Ci,Bo),n=i.nodeType,n){case 9:case 11:i=(i=i.documentElement)?i.namespaceURI:Xe(null,"");break;default:n=n===8?i.parentNode:i,i=n.namespaceURI||null,n=n.tagName,i=Xe(i,n)}Vt(Ci),zt(Ci,i)}function Us(){Vt(Ci),Vt(Ho),Vt(jo)}function mp(n){Xr(jo.current);var i=Xr(Ci.current),a=Xe(i,n.type);i!==a&&(zt(Ho,n),zt(Ci,a))}function _u(n){Ho.current===n&&(Vt(Ci),Vt(Ho))}var Xt=pr(0);function il(n){for(var i=n;i!==null;){if(i.tag===13){var a=i.memoizedState;if(a!==null&&(a=a.dehydrated,a===null||a.data==="$?"||a.data==="$!"))return i}else if(i.tag===19&&i.memoizedProps.revealOrder!==void 0){if((i.flags&128)!==0)return i}else if(i.child!==null){i.child.return=i,i=i.child;continue}if(i===n)break;for(;i.sibling===null;){if(i.return===null||i.return===n)return null;i=i.return}i.sibling.return=i.return,i=i.sibling}return null}var yu=[];function Su(){for(var n=0;n<yu.length;n++)yu[n]._workInProgressVersionPrimary=null;yu.length=0}var rl=T.ReactCurrentDispatcher,Mu=T.ReactCurrentBatchConfig,Yr=0,Yt=null,on=null,hn=null,sl=!1,Vo=!1,Go=0,dv=0;function Mn(){throw Error(t(321))}function Eu(n,i){if(i===null)return!1;for(var a=0;a<i.length&&a<n.length;a++)if(!fi(n[a],i[a]))return!1;return!0}function wu(n,i,a,c,f,x){if(Yr=x,Yt=i,i.memoizedState=null,i.updateQueue=null,i.lanes=0,rl.current=n===null||n.memoizedState===null?mv:gv,n=a(c,f),Vo){x=0;do{if(Vo=!1,Go=0,25<=x)throw Error(t(301));x+=1,hn=on=null,i.updateQueue=null,rl.current=xv,n=a(c,f)}while(Vo)}if(rl.current=ll,i=on!==null&&on.next!==null,Yr=0,hn=on=Yt=null,sl=!1,i)throw Error(t(300));return n}function bu(){var n=Go!==0;return Go=0,n}function Ri(){var n={memoizedState:null,baseState:null,baseQueue:null,queue:null,next:null};return hn===null?Yt.memoizedState=hn=n:hn=hn.next=n,hn}function ii(){if(on===null){var n=Yt.alternate;n=n!==null?n.memoizedState:null}else n=on.next;var i=hn===null?Yt.memoizedState:hn.next;if(i!==null)hn=i,on=n;else{if(n===null)throw Error(t(310));on=n,n={memoizedState:on.memoizedState,baseState:on.baseState,baseQueue:on.baseQueue,queue:on.queue,next:null},hn===null?Yt.memoizedState=hn=n:hn=hn.next=n}return hn}function Wo(n,i){return typeof i=="function"?i(n):i}function Tu(n){var i=ii(),a=i.queue;if(a===null)throw Error(t(311));a.lastRenderedReducer=n;var c=on,f=c.baseQueue,x=a.pending;if(x!==null){if(f!==null){var A=f.next;f.next=x.next,x.next=A}c.baseQueue=f=x,a.pending=null}if(f!==null){x=f.next,c=c.baseState;var k=A=null,H=null,te=x;do{var ye=te.lane;if((Yr&ye)===ye)H!==null&&(H=H.next={lane:0,action:te.action,hasEagerState:te.hasEagerState,eagerState:te.eagerState,next:null}),c=te.hasEagerState?te.eagerState:n(c,te.action);else{var Se={lane:ye,action:te.action,hasEagerState:te.hasEagerState,eagerState:te.eagerState,next:null};H===null?(k=H=Se,A=c):H=H.next=Se,Yt.lanes|=ye,$r|=ye}te=te.next}while(te!==null&&te!==x);H===null?A=c:H.next=k,fi(c,i.memoizedState)||(zn=!0),i.memoizedState=c,i.baseState=A,i.baseQueue=H,a.lastRenderedState=c}if(n=a.interleaved,n!==null){f=n;do x=f.lane,Yt.lanes|=x,$r|=x,f=f.next;while(f!==n)}else f===null&&(a.lanes=0);return[i.memoizedState,a.dispatch]}function Au(n){var i=ii(),a=i.queue;if(a===null)throw Error(t(311));a.lastRenderedReducer=n;var c=a.dispatch,f=a.pending,x=i.memoizedState;if(f!==null){a.pending=null;var A=f=f.next;do x=n(x,A.action),A=A.next;while(A!==f);fi(x,i.memoizedState)||(zn=!0),i.memoizedState=x,i.baseQueue===null&&(i.baseState=x),a.lastRenderedState=x}return[x,c]}function gp(){}function xp(n,i){var a=Yt,c=ii(),f=i(),x=!fi(c.memoizedState,f);if(x&&(c.memoizedState=f,zn=!0),c=c.queue,Cu(yp.bind(null,a,c,n),[n]),c.getSnapshot!==i||x||hn!==null&&hn.memoizedState.tag&1){if(a.flags|=2048,Xo(9,_p.bind(null,a,c,f,i),void 0,null),fn===null)throw Error(t(349));(Yr&30)!==0||vp(a,i,f)}return f}function vp(n,i,a){n.flags|=16384,n={getSnapshot:i,value:a},i=Yt.updateQueue,i===null?(i={lastEffect:null,stores:null},Yt.updateQueue=i,i.stores=[n]):(a=i.stores,a===null?i.stores=[n]:a.push(n))}function _p(n,i,a,c){i.value=a,i.getSnapshot=c,Sp(i)&&Mp(n)}function yp(n,i,a){return a(function(){Sp(i)&&Mp(n)})}function Sp(n){var i=n.getSnapshot;n=n.value;try{var a=i();return!fi(n,a)}catch{return!0}}function Mp(n){var i=Vi(n,1);i!==null&&vi(i,n,1,-1)}function Ep(n){var i=Ri();return typeof n=="function"&&(n=n()),i.memoizedState=i.baseState=n,n={pending:null,interleaved:null,lanes:0,dispatch:null,lastRenderedReducer:Wo,lastRenderedState:n},i.queue=n,n=n.dispatch=pv.bind(null,Yt,n),[i.memoizedState,n]}function Xo(n,i,a,c){return n={tag:n,create:i,destroy:a,deps:c,next:null},i=Yt.updateQueue,i===null?(i={lastEffect:null,stores:null},Yt.updateQueue=i,i.lastEffect=n.next=n):(a=i.lastEffect,a===null?i.lastEffect=n.next=n:(c=a.next,a.next=n,n.next=c,i.lastEffect=n)),n}function wp(){return ii().memoizedState}function ol(n,i,a,c){var f=Ri();Yt.flags|=n,f.memoizedState=Xo(1|i,a,void 0,c===void 0?null:c)}function al(n,i,a,c){var f=ii();c=c===void 0?null:c;var x=void 0;if(on!==null){var A=on.memoizedState;if(x=A.destroy,c!==null&&Eu(c,A.deps)){f.memoizedState=Xo(i,a,x,c);return}}Yt.flags|=n,f.memoizedState=Xo(1|i,a,x,c)}function bp(n,i){return ol(8390656,8,n,i)}function Cu(n,i){return al(2048,8,n,i)}function Tp(n,i){return al(4,2,n,i)}function Ap(n,i){return al(4,4,n,i)}function Cp(n,i){if(typeof i=="function")return n=n(),i(n),function(){i(null)};if(i!=null)return n=n(),i.current=n,function(){i.current=null}}function Rp(n,i,a){return a=a!=null?a.concat([n]):null,al(4,4,Cp.bind(null,i,n),a)}function Ru(){}function Np(n,i){var a=ii();i=i===void 0?null:i;var c=a.memoizedState;return c!==null&&i!==null&&Eu(i,c[1])?c[0]:(a.memoizedState=[n,i],n)}function Pp(n,i){var a=ii();i=i===void 0?null:i;var c=a.memoizedState;return c!==null&&i!==null&&Eu(i,c[1])?c[0]:(n=n(),a.memoizedState=[n,i],n)}function Lp(n,i,a){return(Yr&21)===0?(n.baseState&&(n.baseState=!1,zn=!0),n.memoizedState=a):(fi(a,i)||(a=Rn(),Yt.lanes|=a,$r|=a,n.baseState=!0),i)}function hv(n,i){var a=It;It=a!==0&&4>a?a:4,n(!0);var c=Mu.transition;Mu.transition={};try{n(!1),i()}finally{It=a,Mu.transition=c}}function Dp(){return ii().memoizedState}function fv(n,i,a){var c=Mr(n);if(a={lane:c,action:a,hasEagerState:!1,eagerState:null,next:null},Ip(n))Up(i,a);else if(a=dp(n,i,a,c),a!==null){var f=Pn();vi(a,n,c,f),Op(a,i,c)}}function pv(n,i,a){var c=Mr(n),f={lane:c,action:a,hasEagerState:!1,eagerState:null,next:null};if(Ip(n))Up(i,f);else{var x=n.alternate;if(n.lanes===0&&(x===null||x.lanes===0)&&(x=i.lastRenderedReducer,x!==null))try{var A=i.lastRenderedState,k=x(A,a);if(f.hasEagerState=!0,f.eagerState=k,fi(k,A)){var H=i.interleaved;H===null?(f.next=f,gu(i)):(f.next=H.next,H.next=f),i.interleaved=f;return}}catch{}finally{}a=dp(n,i,f,c),a!==null&&(f=Pn(),vi(a,n,c,f),Op(a,i,c))}}function Ip(n){var i=n.alternate;return n===Yt||i!==null&&i===Yt}function Up(n,i){Vo=sl=!0;var a=n.pending;a===null?i.next=i:(i.next=a.next,a.next=i),n.pending=i}function Op(n,i,a){if((a&4194240)!==0){var c=i.lanes;c&=n.pendingLanes,a|=c,i.lanes=a,Pc(n,a)}}var ll={readContext:ni,useCallback:Mn,useContext:Mn,useEffect:Mn,useImperativeHandle:Mn,useInsertionEffect:Mn,useLayoutEffect:Mn,useMemo:Mn,useReducer:Mn,useRef:Mn,useState:Mn,useDebugValue:Mn,useDeferredValue:Mn,useTransition:Mn,useMutableSource:Mn,useSyncExternalStore:Mn,useId:Mn,unstable_isNewReconciler:!1},mv={readContext:ni,useCallback:function(n,i){return Ri().memoizedState=[n,i===void 0?null:i],n},useContext:ni,useEffect:bp,useImperativeHandle:function(n,i,a){return a=a!=null?a.concat([n]):null,ol(4194308,4,Cp.bind(null,i,n),a)},useLayoutEffect:function(n,i){return ol(4194308,4,n,i)},useInsertionEffect:function(n,i){return ol(4,2,n,i)},useMemo:function(n,i){var a=Ri();return i=i===void 0?null:i,n=n(),a.memoizedState=[n,i],n},useReducer:function(n,i,a){var c=Ri();return i=a!==void 0?a(i):i,c.memoizedState=c.baseState=i,n={pending:null,interleaved:null,lanes:0,dispatch:null,lastRenderedReducer:n,lastRenderedState:i},c.queue=n,n=n.dispatch=fv.bind(null,Yt,n),[c.memoizedState,n]},useRef:function(n){var i=Ri();return n={current:n},i.memoizedState=n},useState:Ep,useDebugValue:Ru,useDeferredValue:function(n){return Ri().memoizedState=n},useTransition:function(){var n=Ep(!1),i=n[0];return n=hv.bind(null,n[1]),Ri().memoizedState=n,[i,n]},useMutableSource:function(){},useSyncExternalStore:function(n,i,a){var c=Yt,f=Ri();if(Wt){if(a===void 0)throw Error(t(407));a=a()}else{if(a=i(),fn===null)throw Error(t(349));(Yr&30)!==0||vp(c,i,a)}f.memoizedState=a;var x={value:a,getSnapshot:i};return f.queue=x,bp(yp.bind(null,c,x,n),[n]),c.flags|=2048,Xo(9,_p.bind(null,c,x,a,i),void 0,null),a},useId:function(){var n=Ri(),i=fn.identifierPrefix;if(Wt){var a=ji,c=Hi;a=(c&~(1<<32-dt(c)-1)).toString(32)+a,i=":"+i+"R"+a,a=Go++,0<a&&(i+="H"+a.toString(32)),i+=":"}else a=dv++,i=":"+i+"r"+a.toString(32)+":";return n.memoizedState=i},unstable_isNewReconciler:!1},gv={readContext:ni,useCallback:Np,useContext:ni,useEffect:Cu,useImperativeHandle:Rp,useInsertionEffect:Tp,useLayoutEffect:Ap,useMemo:Pp,useReducer:Tu,useRef:wp,useState:function(){return Tu(Wo)},useDebugValue:Ru,useDeferredValue:function(n){var i=ii();return Lp(i,on.memoizedState,n)},useTransition:function(){var n=Tu(Wo)[0],i=ii().memoizedState;return[n,i]},useMutableSource:gp,useSyncExternalStore:xp,useId:Dp,unstable_isNewReconciler:!1},xv={readContext:ni,useCallback:Np,useContext:ni,useEffect:Cu,useImperativeHandle:Rp,useInsertionEffect:Tp,useLayoutEffect:Ap,useMemo:Pp,useReducer:Au,useRef:wp,useState:function(){return Au(Wo)},useDebugValue:Ru,useDeferredValue:function(n){var i=ii();return on===null?i.memoizedState=n:Lp(i,on.memoizedState,n)},useTransition:function(){var n=Au(Wo)[0],i=ii().memoizedState;return[n,i]},useMutableSource:gp,useSyncExternalStore:xp,useId:Dp,unstable_isNewReconciler:!1};function mi(n,i){if(n&&n.defaultProps){i=oe({},i),n=n.defaultProps;for(var a in n)i[a]===void 0&&(i[a]=n[a]);return i}return i}function Nu(n,i,a,c){i=n.memoizedState,a=a(c,i),a=a==null?i:oe({},i,a),n.memoizedState=a,n.lanes===0&&(n.updateQueue.baseState=a)}var cl={isMounted:function(n){return(n=n._reactInternals)?bi(n)===n:!1},enqueueSetState:function(n,i,a){n=n._reactInternals;var c=Pn(),f=Mr(n),x=Gi(c,f);x.payload=i,a!=null&&(x.callback=a),i=vr(n,x,f),i!==null&&(vi(i,n,f,c),tl(i,n,f))},enqueueReplaceState:function(n,i,a){n=n._reactInternals;var c=Pn(),f=Mr(n),x=Gi(c,f);x.tag=1,x.payload=i,a!=null&&(x.callback=a),i=vr(n,x,f),i!==null&&(vi(i,n,f,c),tl(i,n,f))},enqueueForceUpdate:function(n,i){n=n._reactInternals;var a=Pn(),c=Mr(n),f=Gi(a,c);f.tag=2,i!=null&&(f.callback=i),i=vr(n,f,c),i!==null&&(vi(i,n,c,a),tl(i,n,c))}};function kp(n,i,a,c,f,x,A){return n=n.stateNode,typeof n.shouldComponentUpdate=="function"?n.shouldComponentUpdate(c,x,A):i.prototype&&i.prototype.isPureReactComponent?!Lo(a,c)||!Lo(f,x):!0}function Fp(n,i,a){var c=!1,f=mr,x=i.contextType;return typeof x=="object"&&x!==null?x=ni(x):(f=Fn(i)?jr:Sn.current,c=i.contextTypes,x=(c=c!=null)?Cs(n,f):mr),i=new i(a,x),n.memoizedState=i.state!==null&&i.state!==void 0?i.state:null,i.updater=cl,n.stateNode=i,i._reactInternals=n,c&&(n=n.stateNode,n.__reactInternalMemoizedUnmaskedChildContext=f,n.__reactInternalMemoizedMaskedChildContext=x),i}function zp(n,i,a,c){n=i.state,typeof i.componentWillReceiveProps=="function"&&i.componentWillReceiveProps(a,c),typeof i.UNSAFE_componentWillReceiveProps=="function"&&i.UNSAFE_componentWillReceiveProps(a,c),i.state!==n&&cl.enqueueReplaceState(i,i.state,null)}function Pu(n,i,a,c){var f=n.stateNode;f.props=a,f.state=n.memoizedState,f.refs={},xu(n);var x=i.contextType;typeof x=="object"&&x!==null?f.context=ni(x):(x=Fn(i)?jr:Sn.current,f.context=Cs(n,x)),f.state=n.memoizedState,x=i.getDerivedStateFromProps,typeof x=="function"&&(Nu(n,i,x,a),f.state=n.memoizedState),typeof i.getDerivedStateFromProps=="function"||typeof f.getSnapshotBeforeUpdate=="function"||typeof f.UNSAFE_componentWillMount!="function"&&typeof f.componentWillMount!="function"||(i=f.state,typeof f.componentWillMount=="function"&&f.componentWillMount(),typeof f.UNSAFE_componentWillMount=="function"&&f.UNSAFE_componentWillMount(),i!==f.state&&cl.enqueueReplaceState(f,f.state,null),nl(n,a,f,c),f.state=n.memoizedState),typeof f.componentDidMount=="function"&&(n.flags|=4194308)}function Os(n,i){try{var a="",c=i;do a+=ce(c),c=c.return;while(c);var f=a}catch(x){f=`
Error generating stack: `+x.message+`
`+x.stack}return{value:n,source:i,stack:f,digest:null}}function Lu(n,i,a){return{value:n,source:null,stack:a??null,digest:i??null}}function Du(n,i){try{console.error(i.value)}catch(a){setTimeout(function(){throw a})}}var vv=typeof WeakMap=="function"?WeakMap:Map;function Bp(n,i,a){a=Gi(-1,a),a.tag=3,a.payload={element:null};var c=i.value;return a.callback=function(){gl||(gl=!0,$u=c),Du(n,i)},a}function Hp(n,i,a){a=Gi(-1,a),a.tag=3;var c=n.type.getDerivedStateFromError;if(typeof c=="function"){var f=i.value;a.payload=function(){return c(f)},a.callback=function(){Du(n,i)}}var x=n.stateNode;return x!==null&&typeof x.componentDidCatch=="function"&&(a.callback=function(){Du(n,i),typeof c!="function"&&(yr===null?yr=new Set([this]):yr.add(this));var A=i.stack;this.componentDidCatch(i.value,{componentStack:A!==null?A:""})}),a}function jp(n,i,a){var c=n.pingCache;if(c===null){c=n.pingCache=new vv;var f=new Set;c.set(i,f)}else f=c.get(i),f===void 0&&(f=new Set,c.set(i,f));f.has(a)||(f.add(a),n=Lv.bind(null,n,i,a),i.then(n,n))}function Vp(n){do{var i;if((i=n.tag===13)&&(i=n.memoizedState,i=i!==null?i.dehydrated!==null:!0),i)return n;n=n.return}while(n!==null);return null}function Gp(n,i,a,c,f){return(n.mode&1)===0?(n===i?n.flags|=65536:(n.flags|=128,a.flags|=131072,a.flags&=-52805,a.tag===1&&(a.alternate===null?a.tag=17:(i=Gi(-1,1),i.tag=2,vr(a,i,1))),a.lanes|=1),n):(n.flags|=65536,n.lanes=f,n)}var _v=T.ReactCurrentOwner,zn=!1;function Nn(n,i,a,c){i.child=n===null?up(i,null,a,c):Ls(i,n.child,a,c)}function Wp(n,i,a,c,f){a=a.render;var x=i.ref;return Is(i,f),c=wu(n,i,a,c,x,f),a=bu(),n!==null&&!zn?(i.updateQueue=n.updateQueue,i.flags&=-2053,n.lanes&=~f,Wi(n,i,f)):(Wt&&a&&au(i),i.flags|=1,Nn(n,i,c,f),i.child)}function Xp(n,i,a,c,f){if(n===null){var x=a.type;return typeof x=="function"&&!td(x)&&x.defaultProps===void 0&&a.compare===null&&a.defaultProps===void 0?(i.tag=15,i.type=x,Yp(n,i,x,c,f)):(n=Ml(a.type,null,c,i,i.mode,f),n.ref=i.ref,n.return=i,i.child=n)}if(x=n.child,(n.lanes&f)===0){var A=x.memoizedProps;if(a=a.compare,a=a!==null?a:Lo,a(A,c)&&n.ref===i.ref)return Wi(n,i,f)}return i.flags|=1,n=wr(x,c),n.ref=i.ref,n.return=i,i.child=n}function Yp(n,i,a,c,f){if(n!==null){var x=n.memoizedProps;if(Lo(x,c)&&n.ref===i.ref)if(zn=!1,i.pendingProps=c=x,(n.lanes&f)!==0)(n.flags&131072)!==0&&(zn=!0);else return i.lanes=n.lanes,Wi(n,i,f)}return Iu(n,i,a,c,f)}function $p(n,i,a){var c=i.pendingProps,f=c.children,x=n!==null?n.memoizedState:null;if(c.mode==="hidden")if((i.mode&1)===0)i.memoizedState={baseLanes:0,cachePool:null,transitions:null},zt(Fs,$n),$n|=a;else{if((a&1073741824)===0)return n=x!==null?x.baseLanes|a:a,i.lanes=i.childLanes=1073741824,i.memoizedState={baseLanes:n,cachePool:null,transitions:null},i.updateQueue=null,zt(Fs,$n),$n|=n,null;i.memoizedState={baseLanes:0,cachePool:null,transitions:null},c=x!==null?x.baseLanes:a,zt(Fs,$n),$n|=c}else x!==null?(c=x.baseLanes|a,i.memoizedState=null):c=a,zt(Fs,$n),$n|=c;return Nn(n,i,f,a),i.child}function qp(n,i){var a=i.ref;(n===null&&a!==null||n!==null&&n.ref!==a)&&(i.flags|=512,i.flags|=2097152)}function Iu(n,i,a,c,f){var x=Fn(a)?jr:Sn.current;return x=Cs(i,x),Is(i,f),a=wu(n,i,a,c,x,f),c=bu(),n!==null&&!zn?(i.updateQueue=n.updateQueue,i.flags&=-2053,n.lanes&=~f,Wi(n,i,f)):(Wt&&c&&au(i),i.flags|=1,Nn(n,i,a,f),i.child)}function Kp(n,i,a,c,f){if(Fn(a)){var x=!0;Ya(i)}else x=!1;if(Is(i,f),i.stateNode===null)dl(n,i),Fp(i,a,c),Pu(i,a,c,f),c=!0;else if(n===null){var A=i.stateNode,k=i.memoizedProps;A.props=k;var H=A.context,te=a.contextType;typeof te=="object"&&te!==null?te=ni(te):(te=Fn(a)?jr:Sn.current,te=Cs(i,te));var ye=a.getDerivedStateFromProps,Se=typeof ye=="function"||typeof A.getSnapshotBeforeUpdate=="function";Se||typeof A.UNSAFE_componentWillReceiveProps!="function"&&typeof A.componentWillReceiveProps!="function"||(k!==c||H!==te)&&zp(i,A,c,te),xr=!1;var ve=i.memoizedState;A.state=ve,nl(i,c,A,f),H=i.memoizedState,k!==c||ve!==H||kn.current||xr?(typeof ye=="function"&&(Nu(i,a,ye,c),H=i.memoizedState),(k=xr||kp(i,a,k,c,ve,H,te))?(Se||typeof A.UNSAFE_componentWillMount!="function"&&typeof A.componentWillMount!="function"||(typeof A.componentWillMount=="function"&&A.componentWillMount(),typeof A.UNSAFE_componentWillMount=="function"&&A.UNSAFE_componentWillMount()),typeof A.componentDidMount=="function"&&(i.flags|=4194308)):(typeof A.componentDidMount=="function"&&(i.flags|=4194308),i.memoizedProps=c,i.memoizedState=H),A.props=c,A.state=H,A.context=te,c=k):(typeof A.componentDidMount=="function"&&(i.flags|=4194308),c=!1)}else{A=i.stateNode,hp(n,i),k=i.memoizedProps,te=i.type===i.elementType?k:mi(i.type,k),A.props=te,Se=i.pendingProps,ve=A.context,H=a.contextType,typeof H=="object"&&H!==null?H=ni(H):(H=Fn(a)?jr:Sn.current,H=Cs(i,H));var ke=a.getDerivedStateFromProps;(ye=typeof ke=="function"||typeof A.getSnapshotBeforeUpdate=="function")||typeof A.UNSAFE_componentWillReceiveProps!="function"&&typeof A.componentWillReceiveProps!="function"||(k!==Se||ve!==H)&&zp(i,A,c,H),xr=!1,ve=i.memoizedState,A.state=ve,nl(i,c,A,f);var je=i.memoizedState;k!==Se||ve!==je||kn.current||xr?(typeof ke=="function"&&(Nu(i,a,ke,c),je=i.memoizedState),(te=xr||kp(i,a,te,c,ve,je,H)||!1)?(ye||typeof A.UNSAFE_componentWillUpdate!="function"&&typeof A.componentWillUpdate!="function"||(typeof A.componentWillUpdate=="function"&&A.componentWillUpdate(c,je,H),typeof A.UNSAFE_componentWillUpdate=="function"&&A.UNSAFE_componentWillUpdate(c,je,H)),typeof A.componentDidUpdate=="function"&&(i.flags|=4),typeof A.getSnapshotBeforeUpdate=="function"&&(i.flags|=1024)):(typeof A.componentDidUpdate!="function"||k===n.memoizedProps&&ve===n.memoizedState||(i.flags|=4),typeof A.getSnapshotBeforeUpdate!="function"||k===n.memoizedProps&&ve===n.memoizedState||(i.flags|=1024),i.memoizedProps=c,i.memoizedState=je),A.props=c,A.state=je,A.context=H,c=te):(typeof A.componentDidUpdate!="function"||k===n.memoizedProps&&ve===n.memoizedState||(i.flags|=4),typeof A.getSnapshotBeforeUpdate!="function"||k===n.memoizedProps&&ve===n.memoizedState||(i.flags|=1024),c=!1)}return Uu(n,i,a,c,x,f)}function Uu(n,i,a,c,f,x){qp(n,i);var A=(i.flags&128)!==0;if(!c&&!A)return f&&tp(i,a,!1),Wi(n,i,x);c=i.stateNode,_v.current=i;var k=A&&typeof a.getDerivedStateFromError!="function"?null:c.render();return i.flags|=1,n!==null&&A?(i.child=Ls(i,n.child,null,x),i.child=Ls(i,null,k,x)):Nn(n,i,k,x),i.memoizedState=c.state,f&&tp(i,a,!0),i.child}function Zp(n){var i=n.stateNode;i.pendingContext?Qf(n,i.pendingContext,i.pendingContext!==i.context):i.context&&Qf(n,i.context,!1),vu(n,i.containerInfo)}function Jp(n,i,a,c,f){return Ps(),du(f),i.flags|=256,Nn(n,i,a,c),i.child}var Ou={dehydrated:null,treeContext:null,retryLane:0};function ku(n){return{baseLanes:n,cachePool:null,transitions:null}}function Qp(n,i,a){var c=i.pendingProps,f=Xt.current,x=!1,A=(i.flags&128)!==0,k;if((k=A)||(k=n!==null&&n.memoizedState===null?!1:(f&2)!==0),k?(x=!0,i.flags&=-129):(n===null||n.memoizedState!==null)&&(f|=1),zt(Xt,f&1),n===null)return uu(i),n=i.memoizedState,n!==null&&(n=n.dehydrated,n!==null)?((i.mode&1)===0?i.lanes=1:n.data==="$!"?i.lanes=8:i.lanes=1073741824,null):(A=c.children,n=c.fallback,x?(c=i.mode,x=i.child,A={mode:"hidden",children:A},(c&1)===0&&x!==null?(x.childLanes=0,x.pendingProps=A):x=El(A,c,0,null),n=Jr(n,c,a,null),x.return=i,n.return=i,x.sibling=n,i.child=x,i.child.memoizedState=ku(a),i.memoizedState=Ou,n):Fu(i,A));if(f=n.memoizedState,f!==null&&(k=f.dehydrated,k!==null))return yv(n,i,A,c,k,f,a);if(x){x=c.fallback,A=i.mode,f=n.child,k=f.sibling;var H={mode:"hidden",children:c.children};return(A&1)===0&&i.child!==f?(c=i.child,c.childLanes=0,c.pendingProps=H,i.deletions=null):(c=wr(f,H),c.subtreeFlags=f.subtreeFlags&14680064),k!==null?x=wr(k,x):(x=Jr(x,A,a,null),x.flags|=2),x.return=i,c.return=i,c.sibling=x,i.child=c,c=x,x=i.child,A=n.child.memoizedState,A=A===null?ku(a):{baseLanes:A.baseLanes|a,cachePool:null,transitions:A.transitions},x.memoizedState=A,x.childLanes=n.childLanes&~a,i.memoizedState=Ou,c}return x=n.child,n=x.sibling,c=wr(x,{mode:"visible",children:c.children}),(i.mode&1)===0&&(c.lanes=a),c.return=i,c.sibling=null,n!==null&&(a=i.deletions,a===null?(i.deletions=[n],i.flags|=16):a.push(n)),i.child=c,i.memoizedState=null,c}function Fu(n,i){return i=El({mode:"visible",children:i},n.mode,0,null),i.return=n,n.child=i}function ul(n,i,a,c){return c!==null&&du(c),Ls(i,n.child,null,a),n=Fu(i,i.pendingProps.children),n.flags|=2,i.memoizedState=null,n}function yv(n,i,a,c,f,x,A){if(a)return i.flags&256?(i.flags&=-257,c=Lu(Error(t(422))),ul(n,i,A,c)):i.memoizedState!==null?(i.child=n.child,i.flags|=128,null):(x=c.fallback,f=i.mode,c=El({mode:"visible",children:c.children},f,0,null),x=Jr(x,f,A,null),x.flags|=2,c.return=i,x.return=i,c.sibling=x,i.child=c,(i.mode&1)!==0&&Ls(i,n.child,null,A),i.child.memoizedState=ku(A),i.memoizedState=Ou,x);if((i.mode&1)===0)return ul(n,i,A,null);if(f.data==="$!"){if(c=f.nextSibling&&f.nextSibling.dataset,c)var k=c.dgst;return c=k,x=Error(t(419)),c=Lu(x,c,void 0),ul(n,i,A,c)}if(k=(A&n.childLanes)!==0,zn||k){if(c=fn,c!==null){switch(A&-A){case 4:f=2;break;case 16:f=8;break;case 64:case 128:case 256:case 512:case 1024:case 2048:case 4096:case 8192:case 16384:case 32768:case 65536:case 131072:case 262144:case 524288:case 1048576:case 2097152:case 4194304:case 8388608:case 16777216:case 33554432:case 67108864:f=32;break;case 536870912:f=268435456;break;default:f=0}f=(f&(c.suspendedLanes|A))!==0?0:f,f!==0&&f!==x.retryLane&&(x.retryLane=f,Vi(n,f),vi(c,n,f,-1))}return ed(),c=Lu(Error(t(421))),ul(n,i,A,c)}return f.data==="$?"?(i.flags|=128,i.child=n.child,i=Dv.bind(null,n),f._reactRetry=i,null):(n=x.treeContext,Yn=fr(f.nextSibling),Xn=i,Wt=!0,pi=null,n!==null&&(ei[ti++]=Hi,ei[ti++]=ji,ei[ti++]=Vr,Hi=n.id,ji=n.overflow,Vr=i),i=Fu(i,c.children),i.flags|=4096,i)}function em(n,i,a){n.lanes|=i;var c=n.alternate;c!==null&&(c.lanes|=i),mu(n.return,i,a)}function zu(n,i,a,c,f){var x=n.memoizedState;x===null?n.memoizedState={isBackwards:i,rendering:null,renderingStartTime:0,last:c,tail:a,tailMode:f}:(x.isBackwards=i,x.rendering=null,x.renderingStartTime=0,x.last=c,x.tail=a,x.tailMode=f)}function tm(n,i,a){var c=i.pendingProps,f=c.revealOrder,x=c.tail;if(Nn(n,i,c.children,a),c=Xt.current,(c&2)!==0)c=c&1|2,i.flags|=128;else{if(n!==null&&(n.flags&128)!==0)e:for(n=i.child;n!==null;){if(n.tag===13)n.memoizedState!==null&&em(n,a,i);else if(n.tag===19)em(n,a,i);else if(n.child!==null){n.child.return=n,n=n.child;continue}if(n===i)break e;for(;n.sibling===null;){if(n.return===null||n.return===i)break e;n=n.return}n.sibling.return=n.return,n=n.sibling}c&=1}if(zt(Xt,c),(i.mode&1)===0)i.memoizedState=null;else switch(f){case"forwards":for(a=i.child,f=null;a!==null;)n=a.alternate,n!==null&&il(n)===null&&(f=a),a=a.sibling;a=f,a===null?(f=i.child,i.child=null):(f=a.sibling,a.sibling=null),zu(i,!1,f,a,x);break;case"backwards":for(a=null,f=i.child,i.child=null;f!==null;){if(n=f.alternate,n!==null&&il(n)===null){i.child=f;break}n=f.sibling,f.sibling=a,a=f,f=n}zu(i,!0,a,null,x);break;case"together":zu(i,!1,null,null,void 0);break;default:i.memoizedState=null}return i.child}function dl(n,i){(i.mode&1)===0&&n!==null&&(n.alternate=null,i.alternate=null,i.flags|=2)}function Wi(n,i,a){if(n!==null&&(i.dependencies=n.dependencies),$r|=i.lanes,(a&i.childLanes)===0)return null;if(n!==null&&i.child!==n.child)throw Error(t(153));if(i.child!==null){for(n=i.child,a=wr(n,n.pendingProps),i.child=a,a.return=i;n.sibling!==null;)n=n.sibling,a=a.sibling=wr(n,n.pendingProps),a.return=i;a.sibling=null}return i.child}function Sv(n,i,a){switch(i.tag){case 3:Zp(i),Ps();break;case 5:mp(i);break;case 1:Fn(i.type)&&Ya(i);break;case 4:vu(i,i.stateNode.containerInfo);break;case 10:var c=i.type._context,f=i.memoizedProps.value;zt(Qa,c._currentValue),c._currentValue=f;break;case 13:if(c=i.memoizedState,c!==null)return c.dehydrated!==null?(zt(Xt,Xt.current&1),i.flags|=128,null):(a&i.child.childLanes)!==0?Qp(n,i,a):(zt(Xt,Xt.current&1),n=Wi(n,i,a),n!==null?n.sibling:null);zt(Xt,Xt.current&1);break;case 19:if(c=(a&i.childLanes)!==0,(n.flags&128)!==0){if(c)return tm(n,i,a);i.flags|=128}if(f=i.memoizedState,f!==null&&(f.rendering=null,f.tail=null,f.lastEffect=null),zt(Xt,Xt.current),c)break;return null;case 22:case 23:return i.lanes=0,$p(n,i,a)}return Wi(n,i,a)}var nm,Bu,im,rm;nm=function(n,i){for(var a=i.child;a!==null;){if(a.tag===5||a.tag===6)n.appendChild(a.stateNode);else if(a.tag!==4&&a.child!==null){a.child.return=a,a=a.child;continue}if(a===i)break;for(;a.sibling===null;){if(a.return===null||a.return===i)return;a=a.return}a.sibling.return=a.return,a=a.sibling}},Bu=function(){},im=function(n,i,a,c){var f=n.memoizedProps;if(f!==c){n=i.stateNode,Xr(Ci.current);var x=null;switch(a){case"input":f=X(n,f),c=X(n,c),x=[];break;case"select":f=oe({},f,{value:void 0}),c=oe({},c,{value:void 0}),x=[];break;case"textarea":f=R(n,f),c=R(n,c),x=[];break;default:typeof f.onClick!="function"&&typeof c.onClick=="function"&&(n.onclick=Ga)}yt(a,c);var A;a=null;for(te in f)if(!c.hasOwnProperty(te)&&f.hasOwnProperty(te)&&f[te]!=null)if(te==="style"){var k=f[te];for(A in k)k.hasOwnProperty(A)&&(a||(a={}),a[A]="")}else te!=="dangerouslySetInnerHTML"&&te!=="children"&&te!=="suppressContentEditableWarning"&&te!=="suppressHydrationWarning"&&te!=="autoFocus"&&(o.hasOwnProperty(te)?x||(x=[]):(x=x||[]).push(te,null));for(te in c){var H=c[te];if(k=f!=null?f[te]:void 0,c.hasOwnProperty(te)&&H!==k&&(H!=null||k!=null))if(te==="style")if(k){for(A in k)!k.hasOwnProperty(A)||H&&H.hasOwnProperty(A)||(a||(a={}),a[A]="");for(A in H)H.hasOwnProperty(A)&&k[A]!==H[A]&&(a||(a={}),a[A]=H[A])}else a||(x||(x=[]),x.push(te,a)),a=H;else te==="dangerouslySetInnerHTML"?(H=H?H.__html:void 0,k=k?k.__html:void 0,H!=null&&k!==H&&(x=x||[]).push(te,H)):te==="children"?typeof H!="string"&&typeof H!="number"||(x=x||[]).push(te,""+H):te!=="suppressContentEditableWarning"&&te!=="suppressHydrationWarning"&&(o.hasOwnProperty(te)?(H!=null&&te==="onScroll"&&jt("scroll",n),x||k===H||(x=[])):(x=x||[]).push(te,H))}a&&(x=x||[]).push("style",a);var te=x;(i.updateQueue=te)&&(i.flags|=4)}},rm=function(n,i,a,c){a!==c&&(i.flags|=4)};function Yo(n,i){if(!Wt)switch(n.tailMode){case"hidden":i=n.tail;for(var a=null;i!==null;)i.alternate!==null&&(a=i),i=i.sibling;a===null?n.tail=null:a.sibling=null;break;case"collapsed":a=n.tail;for(var c=null;a!==null;)a.alternate!==null&&(c=a),a=a.sibling;c===null?i||n.tail===null?n.tail=null:n.tail.sibling=null:c.sibling=null}}function En(n){var i=n.alternate!==null&&n.alternate.child===n.child,a=0,c=0;if(i)for(var f=n.child;f!==null;)a|=f.lanes|f.childLanes,c|=f.subtreeFlags&14680064,c|=f.flags&14680064,f.return=n,f=f.sibling;else for(f=n.child;f!==null;)a|=f.lanes|f.childLanes,c|=f.subtreeFlags,c|=f.flags,f.return=n,f=f.sibling;return n.subtreeFlags|=c,n.childLanes=a,i}function Mv(n,i,a){var c=i.pendingProps;switch(lu(i),i.tag){case 2:case 16:case 15:case 0:case 11:case 7:case 8:case 12:case 9:case 14:return En(i),null;case 1:return Fn(i.type)&&Xa(),En(i),null;case 3:return c=i.stateNode,Us(),Vt(kn),Vt(Sn),Su(),c.pendingContext&&(c.context=c.pendingContext,c.pendingContext=null),(n===null||n.child===null)&&(Za(i)?i.flags|=4:n===null||n.memoizedState.isDehydrated&&(i.flags&256)===0||(i.flags|=1024,pi!==null&&(Zu(pi),pi=null))),Bu(n,i),En(i),null;case 5:_u(i);var f=Xr(jo.current);if(a=i.type,n!==null&&i.stateNode!=null)im(n,i,a,c,f),n.ref!==i.ref&&(i.flags|=512,i.flags|=2097152);else{if(!c){if(i.stateNode===null)throw Error(t(166));return En(i),null}if(n=Xr(Ci.current),Za(i)){c=i.stateNode,a=i.type;var x=i.memoizedProps;switch(c[Ai]=i,c[ko]=x,n=(i.mode&1)!==0,a){case"dialog":jt("cancel",c),jt("close",c);break;case"iframe":case"object":case"embed":jt("load",c);break;case"video":case"audio":for(f=0;f<Io.length;f++)jt(Io[f],c);break;case"source":jt("error",c);break;case"img":case"image":case"link":jt("error",c),jt("load",c);break;case"details":jt("toggle",c);break;case"input":qt(c,x),jt("invalid",c);break;case"select":c._wrapperState={wasMultiple:!!x.multiple},jt("invalid",c);break;case"textarea":Q(c,x),jt("invalid",c)}yt(a,x),f=null;for(var A in x)if(x.hasOwnProperty(A)){var k=x[A];A==="children"?typeof k=="string"?c.textContent!==k&&(x.suppressHydrationWarning!==!0&&Va(c.textContent,k,n),f=["children",k]):typeof k=="number"&&c.textContent!==""+k&&(x.suppressHydrationWarning!==!0&&Va(c.textContent,k,n),f=["children",""+k]):o.hasOwnProperty(A)&&k!=null&&A==="onScroll"&&jt("scroll",c)}switch(a){case"input":wt(c),Je(c,x,!0);break;case"textarea":wt(c),_e(c);break;case"select":case"option":break;default:typeof x.onClick=="function"&&(c.onclick=Ga)}c=f,i.updateQueue=c,c!==null&&(i.flags|=4)}else{A=f.nodeType===9?f:f.ownerDocument,n==="http://www.w3.org/1999/xhtml"&&(n=pe(a)),n==="http://www.w3.org/1999/xhtml"?a==="script"?(n=A.createElement("div"),n.innerHTML="<script><\/script>",n=n.removeChild(n.firstChild)):typeof c.is=="string"?n=A.createElement(a,{is:c.is}):(n=A.createElement(a),a==="select"&&(A=n,c.multiple?A.multiple=!0:c.size&&(A.size=c.size))):n=A.createElementNS(n,a),n[Ai]=i,n[ko]=c,nm(n,i,!1,!1),i.stateNode=n;e:{switch(A=lt(a,c),a){case"dialog":jt("cancel",n),jt("close",n),f=c;break;case"iframe":case"object":case"embed":jt("load",n),f=c;break;case"video":case"audio":for(f=0;f<Io.length;f++)jt(Io[f],n);f=c;break;case"source":jt("error",n),f=c;break;case"img":case"image":case"link":jt("error",n),jt("load",n),f=c;break;case"details":jt("toggle",n),f=c;break;case"input":qt(n,c),f=X(n,c),jt("invalid",n);break;case"option":f=c;break;case"select":n._wrapperState={wasMultiple:!!c.multiple},f=oe({},c,{value:void 0}),jt("invalid",n);break;case"textarea":Q(n,c),f=R(n,c),jt("invalid",n);break;default:f=c}yt(a,f),k=f;for(x in k)if(k.hasOwnProperty(x)){var H=k[x];x==="style"?it(n,H):x==="dangerouslySetInnerHTML"?(H=H?H.__html:void 0,H!=null&&Fe(n,H)):x==="children"?typeof H=="string"?(a!=="textarea"||H!=="")&&xt(n,H):typeof H=="number"&&xt(n,""+H):x!=="suppressContentEditableWarning"&&x!=="suppressHydrationWarning"&&x!=="autoFocus"&&(o.hasOwnProperty(x)?H!=null&&x==="onScroll"&&jt("scroll",n):H!=null&&C(n,x,H,A))}switch(a){case"input":wt(n),Je(n,c,!1);break;case"textarea":wt(n),_e(n);break;case"option":c.value!=null&&n.setAttribute("value",""+Ae(c.value));break;case"select":n.multiple=!!c.multiple,x=c.value,x!=null?D(n,!!c.multiple,x,!1):c.defaultValue!=null&&D(n,!!c.multiple,c.defaultValue,!0);break;default:typeof f.onClick=="function"&&(n.onclick=Ga)}switch(a){case"button":case"input":case"select":case"textarea":c=!!c.autoFocus;break e;case"img":c=!0;break e;default:c=!1}}c&&(i.flags|=4)}i.ref!==null&&(i.flags|=512,i.flags|=2097152)}return En(i),null;case 6:if(n&&i.stateNode!=null)rm(n,i,n.memoizedProps,c);else{if(typeof c!="string"&&i.stateNode===null)throw Error(t(166));if(a=Xr(jo.current),Xr(Ci.current),Za(i)){if(c=i.stateNode,a=i.memoizedProps,c[Ai]=i,(x=c.nodeValue!==a)&&(n=Xn,n!==null))switch(n.tag){case 3:Va(c.nodeValue,a,(n.mode&1)!==0);break;case 5:n.memoizedProps.suppressHydrationWarning!==!0&&Va(c.nodeValue,a,(n.mode&1)!==0)}x&&(i.flags|=4)}else c=(a.nodeType===9?a:a.ownerDocument).createTextNode(c),c[Ai]=i,i.stateNode=c}return En(i),null;case 13:if(Vt(Xt),c=i.memoizedState,n===null||n.memoizedState!==null&&n.memoizedState.dehydrated!==null){if(Wt&&Yn!==null&&(i.mode&1)!==0&&(i.flags&128)===0)ap(),Ps(),i.flags|=98560,x=!1;else if(x=Za(i),c!==null&&c.dehydrated!==null){if(n===null){if(!x)throw Error(t(318));if(x=i.memoizedState,x=x!==null?x.dehydrated:null,!x)throw Error(t(317));x[Ai]=i}else Ps(),(i.flags&128)===0&&(i.memoizedState=null),i.flags|=4;En(i),x=!1}else pi!==null&&(Zu(pi),pi=null),x=!0;if(!x)return i.flags&65536?i:null}return(i.flags&128)!==0?(i.lanes=a,i):(c=c!==null,c!==(n!==null&&n.memoizedState!==null)&&c&&(i.child.flags|=8192,(i.mode&1)!==0&&(n===null||(Xt.current&1)!==0?an===0&&(an=3):ed())),i.updateQueue!==null&&(i.flags|=4),En(i),null);case 4:return Us(),Bu(n,i),n===null&&Uo(i.stateNode.containerInfo),En(i),null;case 10:return pu(i.type._context),En(i),null;case 17:return Fn(i.type)&&Xa(),En(i),null;case 19:if(Vt(Xt),x=i.memoizedState,x===null)return En(i),null;if(c=(i.flags&128)!==0,A=x.rendering,A===null)if(c)Yo(x,!1);else{if(an!==0||n!==null&&(n.flags&128)!==0)for(n=i.child;n!==null;){if(A=il(n),A!==null){for(i.flags|=128,Yo(x,!1),c=A.updateQueue,c!==null&&(i.updateQueue=c,i.flags|=4),i.subtreeFlags=0,c=a,a=i.child;a!==null;)x=a,n=c,x.flags&=14680066,A=x.alternate,A===null?(x.childLanes=0,x.lanes=n,x.child=null,x.subtreeFlags=0,x.memoizedProps=null,x.memoizedState=null,x.updateQueue=null,x.dependencies=null,x.stateNode=null):(x.childLanes=A.childLanes,x.lanes=A.lanes,x.child=A.child,x.subtreeFlags=0,x.deletions=null,x.memoizedProps=A.memoizedProps,x.memoizedState=A.memoizedState,x.updateQueue=A.updateQueue,x.type=A.type,n=A.dependencies,x.dependencies=n===null?null:{lanes:n.lanes,firstContext:n.firstContext}),a=a.sibling;return zt(Xt,Xt.current&1|2),i.child}n=n.sibling}x.tail!==null&&Ee()>zs&&(i.flags|=128,c=!0,Yo(x,!1),i.lanes=4194304)}else{if(!c)if(n=il(A),n!==null){if(i.flags|=128,c=!0,a=n.updateQueue,a!==null&&(i.updateQueue=a,i.flags|=4),Yo(x,!0),x.tail===null&&x.tailMode==="hidden"&&!A.alternate&&!Wt)return En(i),null}else 2*Ee()-x.renderingStartTime>zs&&a!==1073741824&&(i.flags|=128,c=!0,Yo(x,!1),i.lanes=4194304);x.isBackwards?(A.sibling=i.child,i.child=A):(a=x.last,a!==null?a.sibling=A:i.child=A,x.last=A)}return x.tail!==null?(i=x.tail,x.rendering=i,x.tail=i.sibling,x.renderingStartTime=Ee(),i.sibling=null,a=Xt.current,zt(Xt,c?a&1|2:a&1),i):(En(i),null);case 22:case 23:return Qu(),c=i.memoizedState!==null,n!==null&&n.memoizedState!==null!==c&&(i.flags|=8192),c&&(i.mode&1)!==0?($n&1073741824)!==0&&(En(i),i.subtreeFlags&6&&(i.flags|=8192)):En(i),null;case 24:return null;case 25:return null}throw Error(t(156,i.tag))}function Ev(n,i){switch(lu(i),i.tag){case 1:return Fn(i.type)&&Xa(),n=i.flags,n&65536?(i.flags=n&-65537|128,i):null;case 3:return Us(),Vt(kn),Vt(Sn),Su(),n=i.flags,(n&65536)!==0&&(n&128)===0?(i.flags=n&-65537|128,i):null;case 5:return _u(i),null;case 13:if(Vt(Xt),n=i.memoizedState,n!==null&&n.dehydrated!==null){if(i.alternate===null)throw Error(t(340));Ps()}return n=i.flags,n&65536?(i.flags=n&-65537|128,i):null;case 19:return Vt(Xt),null;case 4:return Us(),null;case 10:return pu(i.type._context),null;case 22:case 23:return Qu(),null;case 24:return null;default:return null}}var hl=!1,wn=!1,wv=typeof WeakSet=="function"?WeakSet:Set,ze=null;function ks(n,i){var a=n.ref;if(a!==null)if(typeof a=="function")try{a(null)}catch(c){Kt(n,i,c)}else a.current=null}function Hu(n,i,a){try{a()}catch(c){Kt(n,i,c)}}var sm=!1;function bv(n,i){if(Qc=La,n=kf(),Wc(n)){if("selectionStart"in n)var a={start:n.selectionStart,end:n.selectionEnd};else e:{a=(a=n.ownerDocument)&&a.defaultView||window;var c=a.getSelection&&a.getSelection();if(c&&c.rangeCount!==0){a=c.anchorNode;var f=c.anchorOffset,x=c.focusNode;c=c.focusOffset;try{a.nodeType,x.nodeType}catch{a=null;break e}var A=0,k=-1,H=-1,te=0,ye=0,Se=n,ve=null;t:for(;;){for(var ke;Se!==a||f!==0&&Se.nodeType!==3||(k=A+f),Se!==x||c!==0&&Se.nodeType!==3||(H=A+c),Se.nodeType===3&&(A+=Se.nodeValue.length),(ke=Se.firstChild)!==null;)ve=Se,Se=ke;for(;;){if(Se===n)break t;if(ve===a&&++te===f&&(k=A),ve===x&&++ye===c&&(H=A),(ke=Se.nextSibling)!==null)break;Se=ve,ve=Se.parentNode}Se=ke}a=k===-1||H===-1?null:{start:k,end:H}}else a=null}a=a||{start:0,end:0}}else a=null;for(eu={focusedElem:n,selectionRange:a},La=!1,ze=i;ze!==null;)if(i=ze,n=i.child,(i.subtreeFlags&1028)!==0&&n!==null)n.return=i,ze=n;else for(;ze!==null;){i=ze;try{var je=i.alternate;if((i.flags&1024)!==0)switch(i.tag){case 0:case 11:case 15:break;case 1:if(je!==null){var Ge=je.memoizedProps,Qt=je.memoizedState,K=i.stateNode,G=K.getSnapshotBeforeUpdate(i.elementType===i.type?Ge:mi(i.type,Ge),Qt);K.__reactInternalSnapshotBeforeUpdate=G}break;case 3:var J=i.stateNode.containerInfo;J.nodeType===1?J.textContent="":J.nodeType===9&&J.documentElement&&J.removeChild(J.documentElement);break;case 5:case 6:case 4:case 17:break;default:throw Error(t(163))}}catch(we){Kt(i,i.return,we)}if(n=i.sibling,n!==null){n.return=i.return,ze=n;break}ze=i.return}return je=sm,sm=!1,je}function $o(n,i,a){var c=i.updateQueue;if(c=c!==null?c.lastEffect:null,c!==null){var f=c=c.next;do{if((f.tag&n)===n){var x=f.destroy;f.destroy=void 0,x!==void 0&&Hu(i,a,x)}f=f.next}while(f!==c)}}function fl(n,i){if(i=i.updateQueue,i=i!==null?i.lastEffect:null,i!==null){var a=i=i.next;do{if((a.tag&n)===n){var c=a.create;a.destroy=c()}a=a.next}while(a!==i)}}function ju(n){var i=n.ref;if(i!==null){var a=n.stateNode;switch(n.tag){case 5:n=a;break;default:n=a}typeof i=="function"?i(n):i.current=n}}function om(n){var i=n.alternate;i!==null&&(n.alternate=null,om(i)),n.child=null,n.deletions=null,n.sibling=null,n.tag===5&&(i=n.stateNode,i!==null&&(delete i[Ai],delete i[ko],delete i[ru],delete i[av],delete i[lv])),n.stateNode=null,n.return=null,n.dependencies=null,n.memoizedProps=null,n.memoizedState=null,n.pendingProps=null,n.stateNode=null,n.updateQueue=null}function am(n){return n.tag===5||n.tag===3||n.tag===4}function lm(n){e:for(;;){for(;n.sibling===null;){if(n.return===null||am(n.return))return null;n=n.return}for(n.sibling.return=n.return,n=n.sibling;n.tag!==5&&n.tag!==6&&n.tag!==18;){if(n.flags&2||n.child===null||n.tag===4)continue e;n.child.return=n,n=n.child}if(!(n.flags&2))return n.stateNode}}function Vu(n,i,a){var c=n.tag;if(c===5||c===6)n=n.stateNode,i?a.nodeType===8?a.parentNode.insertBefore(n,i):a.insertBefore(n,i):(a.nodeType===8?(i=a.parentNode,i.insertBefore(n,a)):(i=a,i.appendChild(n)),a=a._reactRootContainer,a!=null||i.onclick!==null||(i.onclick=Ga));else if(c!==4&&(n=n.child,n!==null))for(Vu(n,i,a),n=n.sibling;n!==null;)Vu(n,i,a),n=n.sibling}function Gu(n,i,a){var c=n.tag;if(c===5||c===6)n=n.stateNode,i?a.insertBefore(n,i):a.appendChild(n);else if(c!==4&&(n=n.child,n!==null))for(Gu(n,i,a),n=n.sibling;n!==null;)Gu(n,i,a),n=n.sibling}var gn=null,gi=!1;function _r(n,i,a){for(a=a.child;a!==null;)cm(n,i,a),a=a.sibling}function cm(n,i,a){if(Mt&&typeof Mt.onCommitFiberUnmount=="function")try{Mt.onCommitFiberUnmount(Nt,a)}catch{}switch(a.tag){case 5:wn||ks(a,i);case 6:var c=gn,f=gi;gn=null,_r(n,i,a),gn=c,gi=f,gn!==null&&(gi?(n=gn,a=a.stateNode,n.nodeType===8?n.parentNode.removeChild(a):n.removeChild(a)):gn.removeChild(a.stateNode));break;case 18:gn!==null&&(gi?(n=gn,a=a.stateNode,n.nodeType===8?iu(n.parentNode,a):n.nodeType===1&&iu(n,a),To(n)):iu(gn,a.stateNode));break;case 4:c=gn,f=gi,gn=a.stateNode.containerInfo,gi=!0,_r(n,i,a),gn=c,gi=f;break;case 0:case 11:case 14:case 15:if(!wn&&(c=a.updateQueue,c!==null&&(c=c.lastEffect,c!==null))){f=c=c.next;do{var x=f,A=x.destroy;x=x.tag,A!==void 0&&((x&2)!==0||(x&4)!==0)&&Hu(a,i,A),f=f.next}while(f!==c)}_r(n,i,a);break;case 1:if(!wn&&(ks(a,i),c=a.stateNode,typeof c.componentWillUnmount=="function"))try{c.props=a.memoizedProps,c.state=a.memoizedState,c.componentWillUnmount()}catch(k){Kt(a,i,k)}_r(n,i,a);break;case 21:_r(n,i,a);break;case 22:a.mode&1?(wn=(c=wn)||a.memoizedState!==null,_r(n,i,a),wn=c):_r(n,i,a);break;default:_r(n,i,a)}}function um(n){var i=n.updateQueue;if(i!==null){n.updateQueue=null;var a=n.stateNode;a===null&&(a=n.stateNode=new wv),i.forEach(function(c){var f=Iv.bind(null,n,c);a.has(c)||(a.add(c),c.then(f,f))})}}function xi(n,i){var a=i.deletions;if(a!==null)for(var c=0;c<a.length;c++){var f=a[c];try{var x=n,A=i,k=A;e:for(;k!==null;){switch(k.tag){case 5:gn=k.stateNode,gi=!1;break e;case 3:gn=k.stateNode.containerInfo,gi=!0;break e;case 4:gn=k.stateNode.containerInfo,gi=!0;break e}k=k.return}if(gn===null)throw Error(t(160));cm(x,A,f),gn=null,gi=!1;var H=f.alternate;H!==null&&(H.return=null),f.return=null}catch(te){Kt(f,i,te)}}if(i.subtreeFlags&12854)for(i=i.child;i!==null;)dm(i,n),i=i.sibling}function dm(n,i){var a=n.alternate,c=n.flags;switch(n.tag){case 0:case 11:case 14:case 15:if(xi(i,n),Ni(n),c&4){try{$o(3,n,n.return),fl(3,n)}catch(Ge){Kt(n,n.return,Ge)}try{$o(5,n,n.return)}catch(Ge){Kt(n,n.return,Ge)}}break;case 1:xi(i,n),Ni(n),c&512&&a!==null&&ks(a,a.return);break;case 5:if(xi(i,n),Ni(n),c&512&&a!==null&&ks(a,a.return),n.flags&32){var f=n.stateNode;try{xt(f,"")}catch(Ge){Kt(n,n.return,Ge)}}if(c&4&&(f=n.stateNode,f!=null)){var x=n.memoizedProps,A=a!==null?a.memoizedProps:x,k=n.type,H=n.updateQueue;if(n.updateQueue=null,H!==null)try{k==="input"&&x.type==="radio"&&x.name!=null&&pt(f,x),lt(k,A);var te=lt(k,x);for(A=0;A<H.length;A+=2){var ye=H[A],Se=H[A+1];ye==="style"?it(f,Se):ye==="dangerouslySetInnerHTML"?Fe(f,Se):ye==="children"?xt(f,Se):C(f,ye,Se,te)}switch(k){case"input":ht(f,x);break;case"textarea":xe(f,x);break;case"select":var ve=f._wrapperState.wasMultiple;f._wrapperState.wasMultiple=!!x.multiple;var ke=x.value;ke!=null?D(f,!!x.multiple,ke,!1):ve!==!!x.multiple&&(x.defaultValue!=null?D(f,!!x.multiple,x.defaultValue,!0):D(f,!!x.multiple,x.multiple?[]:"",!1))}f[ko]=x}catch(Ge){Kt(n,n.return,Ge)}}break;case 6:if(xi(i,n),Ni(n),c&4){if(n.stateNode===null)throw Error(t(162));f=n.stateNode,x=n.memoizedProps;try{f.nodeValue=x}catch(Ge){Kt(n,n.return,Ge)}}break;case 3:if(xi(i,n),Ni(n),c&4&&a!==null&&a.memoizedState.isDehydrated)try{To(i.containerInfo)}catch(Ge){Kt(n,n.return,Ge)}break;case 4:xi(i,n),Ni(n);break;case 13:xi(i,n),Ni(n),f=n.child,f.flags&8192&&(x=f.memoizedState!==null,f.stateNode.isHidden=x,!x||f.alternate!==null&&f.alternate.memoizedState!==null||(Yu=Ee())),c&4&&um(n);break;case 22:if(ye=a!==null&&a.memoizedState!==null,n.mode&1?(wn=(te=wn)||ye,xi(i,n),wn=te):xi(i,n),Ni(n),c&8192){if(te=n.memoizedState!==null,(n.stateNode.isHidden=te)&&!ye&&(n.mode&1)!==0)for(ze=n,ye=n.child;ye!==null;){for(Se=ze=ye;ze!==null;){switch(ve=ze,ke=ve.child,ve.tag){case 0:case 11:case 14:case 15:$o(4,ve,ve.return);break;case 1:ks(ve,ve.return);var je=ve.stateNode;if(typeof je.componentWillUnmount=="function"){c=ve,a=ve.return;try{i=c,je.props=i.memoizedProps,je.state=i.memoizedState,je.componentWillUnmount()}catch(Ge){Kt(c,a,Ge)}}break;case 5:ks(ve,ve.return);break;case 22:if(ve.memoizedState!==null){pm(Se);continue}}ke!==null?(ke.return=ve,ze=ke):pm(Se)}ye=ye.sibling}e:for(ye=null,Se=n;;){if(Se.tag===5){if(ye===null){ye=Se;try{f=Se.stateNode,te?(x=f.style,typeof x.setProperty=="function"?x.setProperty("display","none","important"):x.display="none"):(k=Se.stateNode,H=Se.memoizedProps.style,A=H!=null&&H.hasOwnProperty("display")?H.display:null,k.style.display=tt("display",A))}catch(Ge){Kt(n,n.return,Ge)}}}else if(Se.tag===6){if(ye===null)try{Se.stateNode.nodeValue=te?"":Se.memoizedProps}catch(Ge){Kt(n,n.return,Ge)}}else if((Se.tag!==22&&Se.tag!==23||Se.memoizedState===null||Se===n)&&Se.child!==null){Se.child.return=Se,Se=Se.child;continue}if(Se===n)break e;for(;Se.sibling===null;){if(Se.return===null||Se.return===n)break e;ye===Se&&(ye=null),Se=Se.return}ye===Se&&(ye=null),Se.sibling.return=Se.return,Se=Se.sibling}}break;case 19:xi(i,n),Ni(n),c&4&&um(n);break;case 21:break;default:xi(i,n),Ni(n)}}function Ni(n){var i=n.flags;if(i&2){try{e:{for(var a=n.return;a!==null;){if(am(a)){var c=a;break e}a=a.return}throw Error(t(160))}switch(c.tag){case 5:var f=c.stateNode;c.flags&32&&(xt(f,""),c.flags&=-33);var x=lm(n);Gu(n,x,f);break;case 3:case 4:var A=c.stateNode.containerInfo,k=lm(n);Vu(n,k,A);break;default:throw Error(t(161))}}catch(H){Kt(n,n.return,H)}n.flags&=-3}i&4096&&(n.flags&=-4097)}function Tv(n,i,a){ze=n,hm(n)}function hm(n,i,a){for(var c=(n.mode&1)!==0;ze!==null;){var f=ze,x=f.child;if(f.tag===22&&c){var A=f.memoizedState!==null||hl;if(!A){var k=f.alternate,H=k!==null&&k.memoizedState!==null||wn;k=hl;var te=wn;if(hl=A,(wn=H)&&!te)for(ze=f;ze!==null;)A=ze,H=A.child,A.tag===22&&A.memoizedState!==null?mm(f):H!==null?(H.return=A,ze=H):mm(f);for(;x!==null;)ze=x,hm(x),x=x.sibling;ze=f,hl=k,wn=te}fm(n)}else(f.subtreeFlags&8772)!==0&&x!==null?(x.return=f,ze=x):fm(n)}}function fm(n){for(;ze!==null;){var i=ze;if((i.flags&8772)!==0){var a=i.alternate;try{if((i.flags&8772)!==0)switch(i.tag){case 0:case 11:case 15:wn||fl(5,i);break;case 1:var c=i.stateNode;if(i.flags&4&&!wn)if(a===null)c.componentDidMount();else{var f=i.elementType===i.type?a.memoizedProps:mi(i.type,a.memoizedProps);c.componentDidUpdate(f,a.memoizedState,c.__reactInternalSnapshotBeforeUpdate)}var x=i.updateQueue;x!==null&&pp(i,x,c);break;case 3:var A=i.updateQueue;if(A!==null){if(a=null,i.child!==null)switch(i.child.tag){case 5:a=i.child.stateNode;break;case 1:a=i.child.stateNode}pp(i,A,a)}break;case 5:var k=i.stateNode;if(a===null&&i.flags&4){a=k;var H=i.memoizedProps;switch(i.type){case"button":case"input":case"select":case"textarea":H.autoFocus&&a.focus();break;case"img":H.src&&(a.src=H.src)}}break;case 6:break;case 4:break;case 12:break;case 13:if(i.memoizedState===null){var te=i.alternate;if(te!==null){var ye=te.memoizedState;if(ye!==null){var Se=ye.dehydrated;Se!==null&&To(Se)}}}break;case 19:case 17:case 21:case 22:case 23:case 25:break;default:throw Error(t(163))}wn||i.flags&512&&ju(i)}catch(ve){Kt(i,i.return,ve)}}if(i===n){ze=null;break}if(a=i.sibling,a!==null){a.return=i.return,ze=a;break}ze=i.return}}function pm(n){for(;ze!==null;){var i=ze;if(i===n){ze=null;break}var a=i.sibling;if(a!==null){a.return=i.return,ze=a;break}ze=i.return}}function mm(n){for(;ze!==null;){var i=ze;try{switch(i.tag){case 0:case 11:case 15:var a=i.return;try{fl(4,i)}catch(H){Kt(i,a,H)}break;case 1:var c=i.stateNode;if(typeof c.componentDidMount=="function"){var f=i.return;try{c.componentDidMount()}catch(H){Kt(i,f,H)}}var x=i.return;try{ju(i)}catch(H){Kt(i,x,H)}break;case 5:var A=i.return;try{ju(i)}catch(H){Kt(i,A,H)}}}catch(H){Kt(i,i.return,H)}if(i===n){ze=null;break}var k=i.sibling;if(k!==null){k.return=i.return,ze=k;break}ze=i.return}}var Av=Math.ceil,pl=T.ReactCurrentDispatcher,Wu=T.ReactCurrentOwner,ri=T.ReactCurrentBatchConfig,Tt=0,fn=null,en=null,xn=0,$n=0,Fs=pr(0),an=0,qo=null,$r=0,ml=0,Xu=0,Ko=null,Bn=null,Yu=0,zs=1/0,Xi=null,gl=!1,$u=null,yr=null,xl=!1,Sr=null,vl=0,Zo=0,qu=null,_l=-1,yl=0;function Pn(){return(Tt&6)!==0?Ee():_l!==-1?_l:_l=Ee()}function Mr(n){return(n.mode&1)===0?1:(Tt&2)!==0&&xn!==0?xn&-xn:uv.transition!==null?(yl===0&&(yl=Rn()),yl):(n=It,n!==0||(n=window.event,n=n===void 0?16:xf(n.type)),n)}function vi(n,i,a,c){if(50<Zo)throw Zo=0,qu=null,Error(t(185));On(n,a,c),((Tt&2)===0||n!==fn)&&(n===fn&&((Tt&2)===0&&(ml|=a),an===4&&Er(n,xn)),Hn(n,c),a===1&&Tt===0&&(i.mode&1)===0&&(zs=Ee()+500,$a&&gr()))}function Hn(n,i){var a=n.callbackNode;Jn(n,i);var c=Ti(n,n===fn?xn:0);if(c===0)a!==null&&ie(a),n.callbackNode=null,n.callbackPriority=0;else if(i=c&-c,n.callbackPriority!==i){if(a!=null&&ie(a),i===1)n.tag===0?cv(xm.bind(null,n)):np(xm.bind(null,n)),sv(function(){(Tt&6)===0&&gr()}),a=null;else{switch(cf(c)){case 1:a=Ve;break;case 4:a=rt;break;case 16:a=at;break;case 536870912:a=Et;break;default:a=at}a=bm(a,gm.bind(null,n))}n.callbackPriority=i,n.callbackNode=a}}function gm(n,i){if(_l=-1,yl=0,(Tt&6)!==0)throw Error(t(327));var a=n.callbackNode;if(Bs()&&n.callbackNode!==a)return null;var c=Ti(n,n===fn?xn:0);if(c===0)return null;if((c&30)!==0||(c&n.expiredLanes)!==0||i)i=Sl(n,c);else{i=c;var f=Tt;Tt|=2;var x=_m();(fn!==n||xn!==i)&&(Xi=null,zs=Ee()+500,Kr(n,i));do try{Nv();break}catch(k){vm(n,k)}while(!0);fu(),pl.current=x,Tt=f,en!==null?i=0:(fn=null,xn=0,i=an)}if(i!==0){if(i===2&&(f=Fi(n),f!==0&&(c=f,i=Ku(n,f))),i===1)throw a=qo,Kr(n,0),Er(n,c),Hn(n,Ee()),a;if(i===6)Er(n,c);else{if(f=n.current.alternate,(c&30)===0&&!Cv(f)&&(i=Sl(n,c),i===2&&(x=Fi(n),x!==0&&(c=x,i=Ku(n,x))),i===1))throw a=qo,Kr(n,0),Er(n,c),Hn(n,Ee()),a;switch(n.finishedWork=f,n.finishedLanes=c,i){case 0:case 1:throw Error(t(345));case 2:Zr(n,Bn,Xi);break;case 3:if(Er(n,c),(c&130023424)===c&&(i=Yu+500-Ee(),10<i)){if(Ti(n,0)!==0)break;if(f=n.suspendedLanes,(f&c)!==c){Pn(),n.pingedLanes|=n.suspendedLanes&f;break}n.timeoutHandle=nu(Zr.bind(null,n,Bn,Xi),i);break}Zr(n,Bn,Xi);break;case 4:if(Er(n,c),(c&4194240)===c)break;for(i=n.eventTimes,f=-1;0<c;){var A=31-dt(c);x=1<<A,A=i[A],A>f&&(f=A),c&=~x}if(c=f,c=Ee()-c,c=(120>c?120:480>c?480:1080>c?1080:1920>c?1920:3e3>c?3e3:4320>c?4320:1960*Av(c/1960))-c,10<c){n.timeoutHandle=nu(Zr.bind(null,n,Bn,Xi),c);break}Zr(n,Bn,Xi);break;case 5:Zr(n,Bn,Xi);break;default:throw Error(t(329))}}}return Hn(n,Ee()),n.callbackNode===a?gm.bind(null,n):null}function Ku(n,i){var a=Ko;return n.current.memoizedState.isDehydrated&&(Kr(n,i).flags|=256),n=Sl(n,i),n!==2&&(i=Bn,Bn=a,i!==null&&Zu(i)),n}function Zu(n){Bn===null?Bn=n:Bn.push.apply(Bn,n)}function Cv(n){for(var i=n;;){if(i.flags&16384){var a=i.updateQueue;if(a!==null&&(a=a.stores,a!==null))for(var c=0;c<a.length;c++){var f=a[c],x=f.getSnapshot;f=f.value;try{if(!fi(x(),f))return!1}catch{return!1}}}if(a=i.child,i.subtreeFlags&16384&&a!==null)a.return=i,i=a;else{if(i===n)break;for(;i.sibling===null;){if(i.return===null||i.return===n)return!0;i=i.return}i.sibling.return=i.return,i=i.sibling}}return!0}function Er(n,i){for(i&=~Xu,i&=~ml,n.suspendedLanes|=i,n.pingedLanes&=~i,n=n.expirationTimes;0<i;){var a=31-dt(i),c=1<<a;n[a]=-1,i&=~c}}function xm(n){if((Tt&6)!==0)throw Error(t(327));Bs();var i=Ti(n,0);if((i&1)===0)return Hn(n,Ee()),null;var a=Sl(n,i);if(n.tag!==0&&a===2){var c=Fi(n);c!==0&&(i=c,a=Ku(n,c))}if(a===1)throw a=qo,Kr(n,0),Er(n,i),Hn(n,Ee()),a;if(a===6)throw Error(t(345));return n.finishedWork=n.current.alternate,n.finishedLanes=i,Zr(n,Bn,Xi),Hn(n,Ee()),null}function Ju(n,i){var a=Tt;Tt|=1;try{return n(i)}finally{Tt=a,Tt===0&&(zs=Ee()+500,$a&&gr())}}function qr(n){Sr!==null&&Sr.tag===0&&(Tt&6)===0&&Bs();var i=Tt;Tt|=1;var a=ri.transition,c=It;try{if(ri.transition=null,It=1,n)return n()}finally{It=c,ri.transition=a,Tt=i,(Tt&6)===0&&gr()}}function Qu(){$n=Fs.current,Vt(Fs)}function Kr(n,i){n.finishedWork=null,n.finishedLanes=0;var a=n.timeoutHandle;if(a!==-1&&(n.timeoutHandle=-1,rv(a)),en!==null)for(a=en.return;a!==null;){var c=a;switch(lu(c),c.tag){case 1:c=c.type.childContextTypes,c!=null&&Xa();break;case 3:Us(),Vt(kn),Vt(Sn),Su();break;case 5:_u(c);break;case 4:Us();break;case 13:Vt(Xt);break;case 19:Vt(Xt);break;case 10:pu(c.type._context);break;case 22:case 23:Qu()}a=a.return}if(fn=n,en=n=wr(n.current,null),xn=$n=i,an=0,qo=null,Xu=ml=$r=0,Bn=Ko=null,Wr!==null){for(i=0;i<Wr.length;i++)if(a=Wr[i],c=a.interleaved,c!==null){a.interleaved=null;var f=c.next,x=a.pending;if(x!==null){var A=x.next;x.next=f,c.next=A}a.pending=c}Wr=null}return n}function vm(n,i){do{var a=en;try{if(fu(),rl.current=ll,sl){for(var c=Yt.memoizedState;c!==null;){var f=c.queue;f!==null&&(f.pending=null),c=c.next}sl=!1}if(Yr=0,hn=on=Yt=null,Vo=!1,Go=0,Wu.current=null,a===null||a.return===null){an=1,qo=i,en=null;break}e:{var x=n,A=a.return,k=a,H=i;if(i=xn,k.flags|=32768,H!==null&&typeof H=="object"&&typeof H.then=="function"){var te=H,ye=k,Se=ye.tag;if((ye.mode&1)===0&&(Se===0||Se===11||Se===15)){var ve=ye.alternate;ve?(ye.updateQueue=ve.updateQueue,ye.memoizedState=ve.memoizedState,ye.lanes=ve.lanes):(ye.updateQueue=null,ye.memoizedState=null)}var ke=Vp(A);if(ke!==null){ke.flags&=-257,Gp(ke,A,k,x,i),ke.mode&1&&jp(x,te,i),i=ke,H=te;var je=i.updateQueue;if(je===null){var Ge=new Set;Ge.add(H),i.updateQueue=Ge}else je.add(H);break e}else{if((i&1)===0){jp(x,te,i),ed();break e}H=Error(t(426))}}else if(Wt&&k.mode&1){var Qt=Vp(A);if(Qt!==null){(Qt.flags&65536)===0&&(Qt.flags|=256),Gp(Qt,A,k,x,i),du(Os(H,k));break e}}x=H=Os(H,k),an!==4&&(an=2),Ko===null?Ko=[x]:Ko.push(x),x=A;do{switch(x.tag){case 3:x.flags|=65536,i&=-i,x.lanes|=i;var K=Bp(x,H,i);fp(x,K);break e;case 1:k=H;var G=x.type,J=x.stateNode;if((x.flags&128)===0&&(typeof G.getDerivedStateFromError=="function"||J!==null&&typeof J.componentDidCatch=="function"&&(yr===null||!yr.has(J)))){x.flags|=65536,i&=-i,x.lanes|=i;var we=Hp(x,k,i);fp(x,we);break e}}x=x.return}while(x!==null)}Sm(a)}catch(qe){i=qe,en===a&&a!==null&&(en=a=a.return);continue}break}while(!0)}function _m(){var n=pl.current;return pl.current=ll,n===null?ll:n}function ed(){(an===0||an===3||an===2)&&(an=4),fn===null||($r&268435455)===0&&(ml&268435455)===0||Er(fn,xn)}function Sl(n,i){var a=Tt;Tt|=2;var c=_m();(fn!==n||xn!==i)&&(Xi=null,Kr(n,i));do try{Rv();break}catch(f){vm(n,f)}while(!0);if(fu(),Tt=a,pl.current=c,en!==null)throw Error(t(261));return fn=null,xn=0,an}function Rv(){for(;en!==null;)ym(en)}function Nv(){for(;en!==null&&!$();)ym(en)}function ym(n){var i=wm(n.alternate,n,$n);n.memoizedProps=n.pendingProps,i===null?Sm(n):en=i,Wu.current=null}function Sm(n){var i=n;do{var a=i.alternate;if(n=i.return,(i.flags&32768)===0){if(a=Mv(a,i,$n),a!==null){en=a;return}}else{if(a=Ev(a,i),a!==null){a.flags&=32767,en=a;return}if(n!==null)n.flags|=32768,n.subtreeFlags=0,n.deletions=null;else{an=6,en=null;return}}if(i=i.sibling,i!==null){en=i;return}en=i=n}while(i!==null);an===0&&(an=5)}function Zr(n,i,a){var c=It,f=ri.transition;try{ri.transition=null,It=1,Pv(n,i,a,c)}finally{ri.transition=f,It=c}return null}function Pv(n,i,a,c){do Bs();while(Sr!==null);if((Tt&6)!==0)throw Error(t(327));a=n.finishedWork;var f=n.finishedLanes;if(a===null)return null;if(n.finishedWork=null,n.finishedLanes=0,a===n.current)throw Error(t(177));n.callbackNode=null,n.callbackPriority=0;var x=a.lanes|a.childLanes;if(Ra(n,x),n===fn&&(en=fn=null,xn=0),(a.subtreeFlags&2064)===0&&(a.flags&2064)===0||xl||(xl=!0,bm(at,function(){return Bs(),null})),x=(a.flags&15990)!==0,(a.subtreeFlags&15990)!==0||x){x=ri.transition,ri.transition=null;var A=It;It=1;var k=Tt;Tt|=4,Wu.current=null,bv(n,a),dm(a,n),Zx(eu),La=!!Qc,eu=Qc=null,n.current=a,Tv(a),Te(),Tt=k,It=A,ri.transition=x}else n.current=a;if(xl&&(xl=!1,Sr=n,vl=f),x=n.pendingLanes,x===0&&(yr=null),_n(a.stateNode),Hn(n,Ee()),i!==null)for(c=n.onRecoverableError,a=0;a<i.length;a++)f=i[a],c(f.value,{componentStack:f.stack,digest:f.digest});if(gl)throw gl=!1,n=$u,$u=null,n;return(vl&1)!==0&&n.tag!==0&&Bs(),x=n.pendingLanes,(x&1)!==0?n===qu?Zo++:(Zo=0,qu=n):Zo=0,gr(),null}function Bs(){if(Sr!==null){var n=cf(vl),i=ri.transition,a=It;try{if(ri.transition=null,It=16>n?16:n,Sr===null)var c=!1;else{if(n=Sr,Sr=null,vl=0,(Tt&6)!==0)throw Error(t(331));var f=Tt;for(Tt|=4,ze=n.current;ze!==null;){var x=ze,A=x.child;if((ze.flags&16)!==0){var k=x.deletions;if(k!==null){for(var H=0;H<k.length;H++){var te=k[H];for(ze=te;ze!==null;){var ye=ze;switch(ye.tag){case 0:case 11:case 15:$o(8,ye,x)}var Se=ye.child;if(Se!==null)Se.return=ye,ze=Se;else for(;ze!==null;){ye=ze;var ve=ye.sibling,ke=ye.return;if(om(ye),ye===te){ze=null;break}if(ve!==null){ve.return=ke,ze=ve;break}ze=ke}}}var je=x.alternate;if(je!==null){var Ge=je.child;if(Ge!==null){je.child=null;do{var Qt=Ge.sibling;Ge.sibling=null,Ge=Qt}while(Ge!==null)}}ze=x}}if((x.subtreeFlags&2064)!==0&&A!==null)A.return=x,ze=A;else e:for(;ze!==null;){if(x=ze,(x.flags&2048)!==0)switch(x.tag){case 0:case 11:case 15:$o(9,x,x.return)}var K=x.sibling;if(K!==null){K.return=x.return,ze=K;break e}ze=x.return}}var G=n.current;for(ze=G;ze!==null;){A=ze;var J=A.child;if((A.subtreeFlags&2064)!==0&&J!==null)J.return=A,ze=J;else e:for(A=G;ze!==null;){if(k=ze,(k.flags&2048)!==0)try{switch(k.tag){case 0:case 11:case 15:fl(9,k)}}catch(qe){Kt(k,k.return,qe)}if(k===A){ze=null;break e}var we=k.sibling;if(we!==null){we.return=k.return,ze=we;break e}ze=k.return}}if(Tt=f,gr(),Mt&&typeof Mt.onPostCommitFiberRoot=="function")try{Mt.onPostCommitFiberRoot(Nt,n)}catch{}c=!0}return c}finally{It=a,ri.transition=i}}return!1}function Mm(n,i,a){i=Os(a,i),i=Bp(n,i,1),n=vr(n,i,1),i=Pn(),n!==null&&(On(n,1,i),Hn(n,i))}function Kt(n,i,a){if(n.tag===3)Mm(n,n,a);else for(;i!==null;){if(i.tag===3){Mm(i,n,a);break}else if(i.tag===1){var c=i.stateNode;if(typeof i.type.getDerivedStateFromError=="function"||typeof c.componentDidCatch=="function"&&(yr===null||!yr.has(c))){n=Os(a,n),n=Hp(i,n,1),i=vr(i,n,1),n=Pn(),i!==null&&(On(i,1,n),Hn(i,n));break}}i=i.return}}function Lv(n,i,a){var c=n.pingCache;c!==null&&c.delete(i),i=Pn(),n.pingedLanes|=n.suspendedLanes&a,fn===n&&(xn&a)===a&&(an===4||an===3&&(xn&130023424)===xn&&500>Ee()-Yu?Kr(n,0):Xu|=a),Hn(n,i)}function Em(n,i){i===0&&((n.mode&1)===0?i=1:(i=hi,hi<<=1,(hi&130023424)===0&&(hi=4194304)));var a=Pn();n=Vi(n,i),n!==null&&(On(n,i,a),Hn(n,a))}function Dv(n){var i=n.memoizedState,a=0;i!==null&&(a=i.retryLane),Em(n,a)}function Iv(n,i){var a=0;switch(n.tag){case 13:var c=n.stateNode,f=n.memoizedState;f!==null&&(a=f.retryLane);break;case 19:c=n.stateNode;break;default:throw Error(t(314))}c!==null&&c.delete(i),Em(n,a)}var wm;wm=function(n,i,a){if(n!==null)if(n.memoizedProps!==i.pendingProps||kn.current)zn=!0;else{if((n.lanes&a)===0&&(i.flags&128)===0)return zn=!1,Sv(n,i,a);zn=(n.flags&131072)!==0}else zn=!1,Wt&&(i.flags&1048576)!==0&&ip(i,Ka,i.index);switch(i.lanes=0,i.tag){case 2:var c=i.type;dl(n,i),n=i.pendingProps;var f=Cs(i,Sn.current);Is(i,a),f=wu(null,i,c,n,f,a);var x=bu();return i.flags|=1,typeof f=="object"&&f!==null&&typeof f.render=="function"&&f.$$typeof===void 0?(i.tag=1,i.memoizedState=null,i.updateQueue=null,Fn(c)?(x=!0,Ya(i)):x=!1,i.memoizedState=f.state!==null&&f.state!==void 0?f.state:null,xu(i),f.updater=cl,i.stateNode=f,f._reactInternals=i,Pu(i,c,n,a),i=Uu(null,i,c,!0,x,a)):(i.tag=0,Wt&&x&&au(i),Nn(null,i,f,a),i=i.child),i;case 16:c=i.elementType;e:{switch(dl(n,i),n=i.pendingProps,f=c._init,c=f(c._payload),i.type=c,f=i.tag=Ov(c),n=mi(c,n),f){case 0:i=Iu(null,i,c,n,a);break e;case 1:i=Kp(null,i,c,n,a);break e;case 11:i=Wp(null,i,c,n,a);break e;case 14:i=Xp(null,i,c,mi(c.type,n),a);break e}throw Error(t(306,c,""))}return i;case 0:return c=i.type,f=i.pendingProps,f=i.elementType===c?f:mi(c,f),Iu(n,i,c,f,a);case 1:return c=i.type,f=i.pendingProps,f=i.elementType===c?f:mi(c,f),Kp(n,i,c,f,a);case 3:e:{if(Zp(i),n===null)throw Error(t(387));c=i.pendingProps,x=i.memoizedState,f=x.element,hp(n,i),nl(i,c,null,a);var A=i.memoizedState;if(c=A.element,x.isDehydrated)if(x={element:c,isDehydrated:!1,cache:A.cache,pendingSuspenseBoundaries:A.pendingSuspenseBoundaries,transitions:A.transitions},i.updateQueue.baseState=x,i.memoizedState=x,i.flags&256){f=Os(Error(t(423)),i),i=Jp(n,i,c,a,f);break e}else if(c!==f){f=Os(Error(t(424)),i),i=Jp(n,i,c,a,f);break e}else for(Yn=fr(i.stateNode.containerInfo.firstChild),Xn=i,Wt=!0,pi=null,a=up(i,null,c,a),i.child=a;a;)a.flags=a.flags&-3|4096,a=a.sibling;else{if(Ps(),c===f){i=Wi(n,i,a);break e}Nn(n,i,c,a)}i=i.child}return i;case 5:return mp(i),n===null&&uu(i),c=i.type,f=i.pendingProps,x=n!==null?n.memoizedProps:null,A=f.children,tu(c,f)?A=null:x!==null&&tu(c,x)&&(i.flags|=32),qp(n,i),Nn(n,i,A,a),i.child;case 6:return n===null&&uu(i),null;case 13:return Qp(n,i,a);case 4:return vu(i,i.stateNode.containerInfo),c=i.pendingProps,n===null?i.child=Ls(i,null,c,a):Nn(n,i,c,a),i.child;case 11:return c=i.type,f=i.pendingProps,f=i.elementType===c?f:mi(c,f),Wp(n,i,c,f,a);case 7:return Nn(n,i,i.pendingProps,a),i.child;case 8:return Nn(n,i,i.pendingProps.children,a),i.child;case 12:return Nn(n,i,i.pendingProps.children,a),i.child;case 10:e:{if(c=i.type._context,f=i.pendingProps,x=i.memoizedProps,A=f.value,zt(Qa,c._currentValue),c._currentValue=A,x!==null)if(fi(x.value,A)){if(x.children===f.children&&!kn.current){i=Wi(n,i,a);break e}}else for(x=i.child,x!==null&&(x.return=i);x!==null;){var k=x.dependencies;if(k!==null){A=x.child;for(var H=k.firstContext;H!==null;){if(H.context===c){if(x.tag===1){H=Gi(-1,a&-a),H.tag=2;var te=x.updateQueue;if(te!==null){te=te.shared;var ye=te.pending;ye===null?H.next=H:(H.next=ye.next,ye.next=H),te.pending=H}}x.lanes|=a,H=x.alternate,H!==null&&(H.lanes|=a),mu(x.return,a,i),k.lanes|=a;break}H=H.next}}else if(x.tag===10)A=x.type===i.type?null:x.child;else if(x.tag===18){if(A=x.return,A===null)throw Error(t(341));A.lanes|=a,k=A.alternate,k!==null&&(k.lanes|=a),mu(A,a,i),A=x.sibling}else A=x.child;if(A!==null)A.return=x;else for(A=x;A!==null;){if(A===i){A=null;break}if(x=A.sibling,x!==null){x.return=A.return,A=x;break}A=A.return}x=A}Nn(n,i,f.children,a),i=i.child}return i;case 9:return f=i.type,c=i.pendingProps.children,Is(i,a),f=ni(f),c=c(f),i.flags|=1,Nn(n,i,c,a),i.child;case 14:return c=i.type,f=mi(c,i.pendingProps),f=mi(c.type,f),Xp(n,i,c,f,a);case 15:return Yp(n,i,i.type,i.pendingProps,a);case 17:return c=i.type,f=i.pendingProps,f=i.elementType===c?f:mi(c,f),dl(n,i),i.tag=1,Fn(c)?(n=!0,Ya(i)):n=!1,Is(i,a),Fp(i,c,f),Pu(i,c,f,a),Uu(null,i,c,!0,n,a);case 19:return tm(n,i,a);case 22:return $p(n,i,a)}throw Error(t(156,i.tag))};function bm(n,i){return ne(n,i)}function Uv(n,i,a,c){this.tag=n,this.key=a,this.sibling=this.child=this.return=this.stateNode=this.type=this.elementType=null,this.index=0,this.ref=null,this.pendingProps=i,this.dependencies=this.memoizedState=this.updateQueue=this.memoizedProps=null,this.mode=c,this.subtreeFlags=this.flags=0,this.deletions=null,this.childLanes=this.lanes=0,this.alternate=null}function si(n,i,a,c){return new Uv(n,i,a,c)}function td(n){return n=n.prototype,!(!n||!n.isReactComponent)}function Ov(n){if(typeof n=="function")return td(n)?1:0;if(n!=null){if(n=n.$$typeof,n===ee)return 11;if(n===he)return 14}return 2}function wr(n,i){var a=n.alternate;return a===null?(a=si(n.tag,i,n.key,n.mode),a.elementType=n.elementType,a.type=n.type,a.stateNode=n.stateNode,a.alternate=n,n.alternate=a):(a.pendingProps=i,a.type=n.type,a.flags=0,a.subtreeFlags=0,a.deletions=null),a.flags=n.flags&14680064,a.childLanes=n.childLanes,a.lanes=n.lanes,a.child=n.child,a.memoizedProps=n.memoizedProps,a.memoizedState=n.memoizedState,a.updateQueue=n.updateQueue,i=n.dependencies,a.dependencies=i===null?null:{lanes:i.lanes,firstContext:i.firstContext},a.sibling=n.sibling,a.index=n.index,a.ref=n.ref,a}function Ml(n,i,a,c,f,x){var A=2;if(c=n,typeof n=="function")td(n)&&(A=1);else if(typeof n=="string")A=5;else e:switch(n){case I:return Jr(a.children,f,x,i);case U:A=8,f|=8;break;case P:return n=si(12,a,i,f|2),n.elementType=P,n.lanes=x,n;case q:return n=si(13,a,i,f),n.elementType=q,n.lanes=x,n;case le:return n=si(19,a,i,f),n.elementType=le,n.lanes=x,n;case ue:return El(a,f,x,i);default:if(typeof n=="object"&&n!==null)switch(n.$$typeof){case b:A=10;break e;case z:A=9;break e;case ee:A=11;break e;case he:A=14;break e;case se:A=16,c=null;break e}throw Error(t(130,n==null?n:typeof n,""))}return i=si(A,a,i,f),i.elementType=n,i.type=c,i.lanes=x,i}function Jr(n,i,a,c){return n=si(7,n,c,i),n.lanes=a,n}function El(n,i,a,c){return n=si(22,n,c,i),n.elementType=ue,n.lanes=a,n.stateNode={isHidden:!1},n}function nd(n,i,a){return n=si(6,n,null,i),n.lanes=a,n}function id(n,i,a){return i=si(4,n.children!==null?n.children:[],n.key,i),i.lanes=a,i.stateNode={containerInfo:n.containerInfo,pendingChildren:null,implementation:n.implementation},i}function kv(n,i,a,c,f){this.tag=i,this.containerInfo=n,this.finishedWork=this.pingCache=this.current=this.pendingChildren=null,this.timeoutHandle=-1,this.callbackNode=this.pendingContext=this.context=null,this.callbackPriority=0,this.eventTimes=Qn(0),this.expirationTimes=Qn(-1),this.entangledLanes=this.finishedLanes=this.mutableReadLanes=this.expiredLanes=this.pingedLanes=this.suspendedLanes=this.pendingLanes=0,this.entanglements=Qn(0),this.identifierPrefix=c,this.onRecoverableError=f,this.mutableSourceEagerHydrationData=null}function rd(n,i,a,c,f,x,A,k,H){return n=new kv(n,i,a,k,H),i===1?(i=1,x===!0&&(i|=8)):i=0,x=si(3,null,null,i),n.current=x,x.stateNode=n,x.memoizedState={element:c,isDehydrated:a,cache:null,transitions:null,pendingSuspenseBoundaries:null},xu(x),n}function Fv(n,i,a){var c=3<arguments.length&&arguments[3]!==void 0?arguments[3]:null;return{$$typeof:O,key:c==null?null:""+c,children:n,containerInfo:i,implementation:a}}function Tm(n){if(!n)return mr;n=n._reactInternals;e:{if(bi(n)!==n||n.tag!==1)throw Error(t(170));var i=n;do{switch(i.tag){case 3:i=i.stateNode.context;break e;case 1:if(Fn(i.type)){i=i.stateNode.__reactInternalMemoizedMergedChildContext;break e}}i=i.return}while(i!==null);throw Error(t(171))}if(n.tag===1){var a=n.type;if(Fn(a))return ep(n,a,i)}return i}function Am(n,i,a,c,f,x,A,k,H){return n=rd(a,c,!0,n,f,x,A,k,H),n.context=Tm(null),a=n.current,c=Pn(),f=Mr(a),x=Gi(c,f),x.callback=i??null,vr(a,x,f),n.current.lanes=f,On(n,f,c),Hn(n,c),n}function wl(n,i,a,c){var f=i.current,x=Pn(),A=Mr(f);return a=Tm(a),i.context===null?i.context=a:i.pendingContext=a,i=Gi(x,A),i.payload={element:n},c=c===void 0?null:c,c!==null&&(i.callback=c),n=vr(f,i,A),n!==null&&(vi(n,f,A,x),tl(n,f,A)),A}function bl(n){if(n=n.current,!n.child)return null;switch(n.child.tag){case 5:return n.child.stateNode;default:return n.child.stateNode}}function Cm(n,i){if(n=n.memoizedState,n!==null&&n.dehydrated!==null){var a=n.retryLane;n.retryLane=a!==0&&a<i?a:i}}function sd(n,i){Cm(n,i),(n=n.alternate)&&Cm(n,i)}function zv(){return null}var Rm=typeof reportError=="function"?reportError:function(n){console.error(n)};function od(n){this._internalRoot=n}Tl.prototype.render=od.prototype.render=function(n){var i=this._internalRoot;if(i===null)throw Error(t(409));wl(n,i,null,null)},Tl.prototype.unmount=od.prototype.unmount=function(){var n=this._internalRoot;if(n!==null){this._internalRoot=null;var i=n.containerInfo;qr(function(){wl(null,n,null,null)}),i[zi]=null}};function Tl(n){this._internalRoot=n}Tl.prototype.unstable_scheduleHydration=function(n){if(n){var i=hf();n={blockedOn:null,target:n,priority:i};for(var a=0;a<ur.length&&i!==0&&i<ur[a].priority;a++);ur.splice(a,0,n),a===0&&mf(n)}};function ad(n){return!(!n||n.nodeType!==1&&n.nodeType!==9&&n.nodeType!==11)}function Al(n){return!(!n||n.nodeType!==1&&n.nodeType!==9&&n.nodeType!==11&&(n.nodeType!==8||n.nodeValue!==" react-mount-point-unstable "))}function Nm(){}function Bv(n,i,a,c,f){if(f){if(typeof c=="function"){var x=c;c=function(){var te=bl(A);x.call(te)}}var A=Am(i,c,n,0,null,!1,!1,"",Nm);return n._reactRootContainer=A,n[zi]=A.current,Uo(n.nodeType===8?n.parentNode:n),qr(),A}for(;f=n.lastChild;)n.removeChild(f);if(typeof c=="function"){var k=c;c=function(){var te=bl(H);k.call(te)}}var H=rd(n,0,!1,null,null,!1,!1,"",Nm);return n._reactRootContainer=H,n[zi]=H.current,Uo(n.nodeType===8?n.parentNode:n),qr(function(){wl(i,H,a,c)}),H}function Cl(n,i,a,c,f){var x=a._reactRootContainer;if(x){var A=x;if(typeof f=="function"){var k=f;f=function(){var H=bl(A);k.call(H)}}wl(i,A,n,f)}else A=Bv(a,i,n,f,c);return bl(A)}uf=function(n){switch(n.tag){case 3:var i=n.stateNode;if(i.current.memoizedState.isDehydrated){var a=sn(i.pendingLanes);a!==0&&(Pc(i,a|1),Hn(i,Ee()),(Tt&6)===0&&(zs=Ee()+500,gr()))}break;case 13:qr(function(){var c=Vi(n,1);if(c!==null){var f=Pn();vi(c,n,1,f)}}),sd(n,1)}},Lc=function(n){if(n.tag===13){var i=Vi(n,134217728);if(i!==null){var a=Pn();vi(i,n,134217728,a)}sd(n,134217728)}},df=function(n){if(n.tag===13){var i=Mr(n),a=Vi(n,i);if(a!==null){var c=Pn();vi(a,n,i,c)}sd(n,i)}},hf=function(){return It},ff=function(n,i){var a=It;try{return It=n,i()}finally{It=a}},Pe=function(n,i,a){switch(i){case"input":if(ht(n,a),i=a.name,a.type==="radio"&&i!=null){for(a=n;a.parentNode;)a=a.parentNode;for(a=a.querySelectorAll("input[name="+JSON.stringify(""+i)+'][type="radio"]'),i=0;i<a.length;i++){var c=a[i];if(c!==n&&c.form===n.form){var f=Wa(c);if(!f)throw Error(t(90));gt(c),ht(c,f)}}}break;case"textarea":xe(n,a);break;case"select":i=a.value,i!=null&&D(n,!!a.multiple,i,!1)}},Ht=Ju,rn=qr;var Hv={usingClientEntryPoint:!1,Events:[Fo,Ts,Wa,Ie,ct,Ju]},Jo={findFiberByHostInstance:Hr,bundleType:0,version:"18.3.1",rendererPackageName:"react-dom"},jv={bundleType:Jo.bundleType,version:Jo.version,rendererPackageName:Jo.rendererPackageName,rendererConfig:Jo.rendererConfig,overrideHookState:null,overrideHookStateDeletePath:null,overrideHookStateRenamePath:null,overrideProps:null,overridePropsDeletePath:null,overridePropsRenamePath:null,setErrorHandler:null,setSuspenseHandler:null,scheduleUpdate:null,currentDispatcherRef:T.ReactCurrentDispatcher,findHostInstanceByFiber:function(n){return n=L(n),n===null?null:n.stateNode},findFiberByHostInstance:Jo.findFiberByHostInstance||zv,findHostInstancesForRefresh:null,scheduleRefresh:null,scheduleRoot:null,setRefreshHandler:null,getCurrentFiber:null,reconcilerVersion:"18.3.1-next-f1338f8080-20240426"};if(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__<"u"){var Rl=__REACT_DEVTOOLS_GLOBAL_HOOK__;if(!Rl.isDisabled&&Rl.supportsFiber)try{Nt=Rl.inject(jv),Mt=Rl}catch{}}return jn.__SECRET_INTERNALS_DO_NOT_USE_OR_YOU_WILL_BE_FIRED=Hv,jn.createPortal=function(n,i){var a=2<arguments.length&&arguments[2]!==void 0?arguments[2]:null;if(!ad(i))throw Error(t(200));return Fv(n,i,null,a)},jn.createRoot=function(n,i){if(!ad(n))throw Error(t(299));var a=!1,c="",f=Rm;return i!=null&&(i.unstable_strictMode===!0&&(a=!0),i.identifierPrefix!==void 0&&(c=i.identifierPrefix),i.onRecoverableError!==void 0&&(f=i.onRecoverableError)),i=rd(n,1,!1,null,null,a,!1,c,f),n[zi]=i.current,Uo(n.nodeType===8?n.parentNode:n),new od(i)},jn.findDOMNode=function(n){if(n==null)return null;if(n.nodeType===1)return n;var i=n._reactInternals;if(i===void 0)throw typeof n.render=="function"?Error(t(188)):(n=Object.keys(n).join(","),Error(t(268,n)));return n=L(i),n=n===null?null:n.stateNode,n},jn.flushSync=function(n){return qr(n)},jn.hydrate=function(n,i,a){if(!Al(i))throw Error(t(200));return Cl(null,n,i,!0,a)},jn.hydrateRoot=function(n,i,a){if(!ad(n))throw Error(t(405));var c=a!=null&&a.hydratedSources||null,f=!1,x="",A=Rm;if(a!=null&&(a.unstable_strictMode===!0&&(f=!0),a.identifierPrefix!==void 0&&(x=a.identifierPrefix),a.onRecoverableError!==void 0&&(A=a.onRecoverableError)),i=Am(i,null,n,1,a??null,f,!1,x,A),n[zi]=i.current,Uo(n),c)for(n=0;n<c.length;n++)a=c[n],f=a._getVersion,f=f(a._source),i.mutableSourceEagerHydrationData==null?i.mutableSourceEagerHydrationData=[a,f]:i.mutableSourceEagerHydrationData.push(a,f);return new Tl(i)},jn.render=function(n,i,a){if(!Al(i))throw Error(t(200));return Cl(null,n,i,!1,a)},jn.unmountComponentAtNode=function(n){if(!Al(n))throw Error(t(40));return n._reactRootContainer?(qr(function(){Cl(null,null,n,!1,function(){n._reactRootContainer=null,n[zi]=null})}),!0):!1},jn.unstable_batchedUpdates=Ju,jn.unstable_renderSubtreeIntoContainer=function(n,i,a,c){if(!Al(a))throw Error(t(200));if(n==null||n._reactInternals===void 0)throw Error(t(38));return Cl(n,i,a,!1,c)},jn.version="18.3.1-next-f1338f8080-20240426",jn}var zm;function Jv(){if(zm)return ud.exports;zm=1;function s(){if(!(typeof __REACT_DEVTOOLS_GLOBAL_HOOK__>"u"||typeof __REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE!="function"))try{__REACT_DEVTOOLS_GLOBAL_HOOK__.checkDCE(s)}catch(e){console.error(e)}}return s(),ud.exports=Zv(),ud.exports}var Bm;function Qv(){if(Bm)return Nl;Bm=1;var s=Jv();return Nl.createRoot=s.createRoot,Nl.hydrateRoot=s.hydrateRoot,Nl}var e_=Qv();const t_=lg(e_);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const n_=s=>s.replace(/([a-z0-9])([A-Z])/g,"$1-$2").toLowerCase(),cg=(...s)=>s.filter((e,t,r)=>!!e&&e.trim()!==""&&r.indexOf(e)===t).join(" ").trim();/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */var i_={xmlns:"http://www.w3.org/2000/svg",width:24,height:24,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",strokeWidth:2,strokeLinecap:"round",strokeLinejoin:"round"};/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const r_=Oe.forwardRef(({color:s="currentColor",size:e=24,strokeWidth:t=2,absoluteStrokeWidth:r,className:o="",children:l,iconNode:d,...u},h)=>Oe.createElement("svg",{ref:h,...i_,width:e,height:e,stroke:s,strokeWidth:r?Number(t)*24/Number(e):t,className:cg("lucide",o),...u},[...d.map(([g,v])=>Oe.createElement(g,v)),...Array.isArray(l)?l:[l]]));/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const ot=(s,e)=>{const t=Oe.forwardRef(({className:r,...o},l)=>Oe.createElement(r_,{ref:l,iconNode:e,className:cg(`lucide-${n_(s)}`,r),...o}));return t.displayName=`${s}`,t};/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const s_=ot("Activity",[["path",{d:"M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2",key:"169zse"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const o_=ot("BatteryCharging",[["path",{d:"M15 7h1a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2h-2",key:"1sdynx"}],["path",{d:"M6 7H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h1",key:"1gkd3k"}],["path",{d:"m11 7-3 5h4l-3 5",key:"b4a64w"}],["line",{x1:"22",x2:"22",y1:"11",y2:"13",key:"4dh1rd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const a_=ot("Battery",[["rect",{width:"16",height:"10",x:"2",y:"7",rx:"2",ry:"2",key:"1w10f2"}],["line",{x1:"22",x2:"22",y1:"11",y2:"13",key:"4dh1rd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const jh=ot("Bot",[["path",{d:"M12 8V4H8",key:"hb8ula"}],["rect",{width:"16",height:"12",x:"4",y:"8",rx:"2",key:"enze0r"}],["path",{d:"M2 14h2",key:"vft8re"}],["path",{d:"M20 14h2",key:"4cs60a"}],["path",{d:"M15 13v2",key:"1xurst"}],["path",{d:"M9 13v2",key:"rq6x2g"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const ug=ot("Camera",[["path",{d:"M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z",key:"1tc9qg"}],["circle",{cx:"12",cy:"13",r:"3",key:"1vg3eu"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const l_=ot("ChartColumn",[["path",{d:"M3 3v16a2 2 0 0 0 2 2h16",key:"c24i48"}],["path",{d:"M18 17V9",key:"2bz60n"}],["path",{d:"M13 17V5",key:"1frdt8"}],["path",{d:"M8 17v-3",key:"17ska0"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const c_=ot("ChevronLeft",[["path",{d:"m15 18-6-6 6-6",key:"1wnfg3"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const u_=ot("ChevronRight",[["path",{d:"m9 18 6-6-6-6",key:"mthhwq"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const gc=ot("CircleCheck",[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"m9 12 2 2 4-4",key:"dzmm74"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const d_=ot("CirclePlay",[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["polygon",{points:"10 8 16 12 10 16 10 8",key:"1cimsy"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const h_=ot("CircleX",[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["path",{d:"m15 9-6 6",key:"1uzhvr"}],["path",{d:"m9 9 6 6",key:"z0biqf"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const f_=ot("ClipboardList",[["rect",{width:"8",height:"4",x:"8",y:"2",rx:"1",ry:"1",key:"tgr4d6"}],["path",{d:"M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2",key:"116196"}],["path",{d:"M12 11h4",key:"1jrz19"}],["path",{d:"M12 16h4",key:"n85exb"}],["path",{d:"M8 11h.01",key:"1dfujw"}],["path",{d:"M8 16h.01",key:"18s6g9"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Hm=ot("Clock",[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["polyline",{points:"12 6 12 12 16 14",key:"68esgv"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const p_=ot("Crosshair",[["circle",{cx:"12",cy:"12",r:"10",key:"1mglay"}],["line",{x1:"22",x2:"18",y1:"12",y2:"12",key:"l9bcsi"}],["line",{x1:"6",x2:"2",y1:"12",y2:"12",key:"13hhkx"}],["line",{x1:"12",x2:"12",y1:"6",y2:"2",key:"10w3f3"}],["line",{x1:"12",x2:"12",y1:"22",y2:"18",key:"15g9kq"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const dg=ot("Download",[["path",{d:"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4",key:"ih7n3h"}],["polyline",{points:"7 10 12 15 17 10",key:"2ggqvy"}],["line",{x1:"12",x2:"12",y1:"15",y2:"3",key:"1vk2je"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const m_=ot("Eye",[["path",{d:"M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0",key:"1nclc0"}],["circle",{cx:"12",cy:"12",r:"3",key:"1v7zrd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const g_=ot("Flame",[["path",{d:"M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z",key:"96xj49"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const x_=ot("FlaskConical",[["path",{d:"M14 2v6a2 2 0 0 0 .245.96l5.51 10.08A2 2 0 0 1 18 22H6a2 2 0 0 1-1.755-2.96l5.51-10.08A2 2 0 0 0 10 8V2",key:"18mbvz"}],["path",{d:"M6.453 15h11.094",key:"3shlmq"}],["path",{d:"M8.5 2h7",key:"csnxdl"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const v_=ot("GitCompare",[["circle",{cx:"18",cy:"18",r:"3",key:"1xkwt0"}],["circle",{cx:"6",cy:"6",r:"3",key:"1lh9wr"}],["path",{d:"M13 6h3a2 2 0 0 1 2 2v7",key:"1yeb86"}],["path",{d:"M11 18H8a2 2 0 0 1-2-2V9",key:"19pyzm"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const hg=ot("GitMerge",[["circle",{cx:"18",cy:"18",r:"3",key:"1xkwt0"}],["circle",{cx:"6",cy:"6",r:"3",key:"1lh9wr"}],["path",{d:"M6 21V9a9 9 0 0 0 9 9",key:"7kw0sc"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const fg=ot("History",[["path",{d:"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8",key:"1357e3"}],["path",{d:"M3 3v5h5",key:"1xhq8a"}],["path",{d:"M12 7v5l4 2",key:"1fdv2h"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const __=ot("LayoutDashboard",[["rect",{width:"7",height:"9",x:"3",y:"3",rx:"1",key:"10lvy0"}],["rect",{width:"7",height:"5",x:"14",y:"3",rx:"1",key:"16une8"}],["rect",{width:"7",height:"9",x:"14",y:"12",rx:"1",key:"1hutg5"}],["rect",{width:"7",height:"5",x:"3",y:"16",rx:"1",key:"ldoo1y"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const y_=ot("MessageSquareCode",[["path",{d:"M10 7.5 8 10l2 2.5",key:"xb17xw"}],["path",{d:"m14 7.5 2 2.5-2 2.5",key:"5rap1v"}],["path",{d:"M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z",key:"1lielz"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Vh=ot("OctagonAlert",[["path",{d:"M12 16h.01",key:"1drbdi"}],["path",{d:"M12 8v4",key:"1got3b"}],["path",{d:"M15.312 2a2 2 0 0 1 1.414.586l4.688 4.688A2 2 0 0 1 22 8.688v6.624a2 2 0 0 1-.586 1.414l-4.688 4.688a2 2 0 0 1-1.414.586H8.688a2 2 0 0 1-1.414-.586l-4.688-4.688A2 2 0 0 1 2 15.312V8.688a2 2 0 0 1 .586-1.414l4.688-4.688A2 2 0 0 1 8.688 2z",key:"1fd625"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const pg=ot("PackageCheck",[["path",{d:"m16 16 2 2 4-4",key:"gfu2re"}],["path",{d:"M21 10V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l2-1.14",key:"e7tb2h"}],["path",{d:"m7.5 4.27 9 5.15",key:"1c824w"}],["polyline",{points:"3.29 7 12 12 20.71 7",key:"ousv84"}],["line",{x1:"12",x2:"12",y1:"22",y2:"12",key:"a4e8g8"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const S_=ot("PackagePlus",[["path",{d:"M16 16h6",key:"100bgy"}],["path",{d:"M19 13v6",key:"85cyf1"}],["path",{d:"M21 10V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l2-1.14",key:"e7tb2h"}],["path",{d:"m7.5 4.27 9 5.15",key:"1c824w"}],["polyline",{points:"3.29 7 12 12 20.71 7",key:"ousv84"}],["line",{x1:"12",x2:"12",y1:"22",y2:"12",key:"a4e8g8"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const M_=ot("Package",[["path",{d:"M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z",key:"1a0edw"}],["path",{d:"M12 22V12",key:"d0xqtd"}],["path",{d:"m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7",key:"yx3hmr"}],["path",{d:"m7.5 4.27 9 5.15",key:"1c824w"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const mg=ot("Pause",[["rect",{x:"14",y:"4",width:"4",height:"16",rx:"1",key:"zuxfzm"}],["rect",{x:"6",y:"4",width:"4",height:"16",rx:"1",key:"1okwgv"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Mc=ot("Play",[["polygon",{points:"6 3 20 12 6 21 6 3",key:"1oa8hb"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Ec=ot("Plus",[["path",{d:"M5 12h14",key:"1ays0h"}],["path",{d:"M12 5v14",key:"s699le"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const E_=ot("Radio",[["path",{d:"M4.9 19.1C1 15.2 1 8.8 4.9 4.9",key:"1vaf9d"}],["path",{d:"M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5",key:"u1ii0m"}],["circle",{cx:"12",cy:"12",r:"2",key:"1c9p78"}],["path",{d:"M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5",key:"1j5fej"}],["path",{d:"M19.1 4.9C23 8.8 23 15.1 19.1 19",key:"10b0cb"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Gh=ot("RefreshCw",[["path",{d:"M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8",key:"v9h5vc"}],["path",{d:"M21 3v5h-5",key:"1q7to0"}],["path",{d:"M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16",key:"3uifl3"}],["path",{d:"M8 16H3v5",key:"1cv678"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Wh=ot("RotateCcw",[["path",{d:"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8",key:"1357e3"}],["path",{d:"M3 3v5h5",key:"1xhq8a"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const gg=ot("Route",[["circle",{cx:"6",cy:"19",r:"3",key:"1kj8tv"}],["path",{d:"M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15",key:"1d8sl"}],["circle",{cx:"18",cy:"5",r:"3",key:"gq8acd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const w_=ot("Save",[["path",{d:"M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z",key:"1c8476"}],["path",{d:"M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7",key:"1ydtos"}],["path",{d:"M7 3v4a1 1 0 0 0 1 1h7",key:"t51u73"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const b_=ot("Search",[["circle",{cx:"11",cy:"11",r:"8",key:"4ej97u"}],["path",{d:"m21 21-4.3-4.3",key:"1qie3q"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const T_=ot("Send",[["path",{d:"M14.536 21.686a.5.5 0 0 0 .937-.024l6.5-19a.496.496 0 0 0-.635-.635l-19 6.5a.5.5 0 0 0-.024.937l7.93 3.18a2 2 0 0 1 1.112 1.11z",key:"1ffxy3"}],["path",{d:"m21.854 2.147-10.94 10.939",key:"12cjpa"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const xg=ot("ShieldAlert",[["path",{d:"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z",key:"oel41y"}],["path",{d:"M12 8v4",key:"1got3b"}],["path",{d:"M12 16h.01",key:"1drbdi"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const A_=ot("ShoppingCart",[["circle",{cx:"8",cy:"21",r:"1",key:"jimo8o"}],["circle",{cx:"19",cy:"21",r:"1",key:"13723u"}],["path",{d:"M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12",key:"9zh506"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const C_=ot("SlidersHorizontal",[["line",{x1:"21",x2:"14",y1:"4",y2:"4",key:"obuewd"}],["line",{x1:"10",x2:"3",y1:"4",y2:"4",key:"1q6298"}],["line",{x1:"21",x2:"12",y1:"12",y2:"12",key:"1iu8h1"}],["line",{x1:"8",x2:"3",y1:"12",y2:"12",key:"ntss68"}],["line",{x1:"21",x2:"16",y1:"20",y2:"20",key:"14d8ph"}],["line",{x1:"12",x2:"3",y1:"20",y2:"20",key:"m0wm8r"}],["line",{x1:"14",x2:"14",y1:"2",y2:"6",key:"14e1ph"}],["line",{x1:"8",x2:"8",y1:"10",y2:"14",key:"1i6ji0"}],["line",{x1:"16",x2:"16",y1:"18",y2:"22",key:"1lctlv"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const Xh=ot("Sparkles",[["path",{d:"M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z",key:"4pj2yx"}],["path",{d:"M20 3v4",key:"1olli1"}],["path",{d:"M22 5h-4",key:"1gvqau"}],["path",{d:"M4 17v2",key:"vumght"}],["path",{d:"M5 18H3",key:"zchphs"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const R_=ot("Tag",[["path",{d:"M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z",key:"vktsd0"}],["circle",{cx:"7.5",cy:"7.5",r:".5",fill:"currentColor",key:"kqv944"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const _o=ot("Trash2",[["path",{d:"M3 6h18",key:"d0wm0j"}],["path",{d:"M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6",key:"4alrt4"}],["path",{d:"M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2",key:"v07s0e"}],["line",{x1:"10",x2:"10",y1:"11",y2:"17",key:"1uufr5"}],["line",{x1:"14",x2:"14",y1:"11",y2:"17",key:"xtxkd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const N_=ot("TrendingUp",[["polyline",{points:"22 7 13.5 15.5 8.5 10.5 2 17",key:"126l90"}],["polyline",{points:"16 7 22 7 22 13",key:"kwv8wd"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const vg=ot("TriangleAlert",[["path",{d:"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",key:"wmoenq"}],["path",{d:"M12 9v4",key:"juzpu7"}],["path",{d:"M12 17h.01",key:"p32p05"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const _g=ot("Wrench",[["path",{d:"M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z",key:"cbrjhi"}]]);/**
 * @license lucide-react v0.468.0 - ISC
 *
 * This source code is licensed under the ISC license.
 * See the LICENSE file in the root directory of this source tree.
 */const qd=ot("Zap",[["path",{d:"M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z",key:"1xq2db"}]]),yg="/api/v1";async function ut(s,e){var r;const t=await fetch(`${yg}${s}`,{headers:{"Content-Type":"application/json",...(e==null?void 0:e.headers)??{}},...e});if(!t.ok){let o=`HTTP ${t.status}`;try{const l=await t.json();o=((r=l==null?void 0:l.error)==null?void 0:r.detail)??o}catch{}throw new Error(o)}return t.json()}const nt={getState:()=>ut("/v2/state"),simControl:s=>ut("/sim/control",{method:"POST",body:JSON.stringify(s)}),resetSim:s=>ut("/v2/sim/reset",{method:"POST",body:JSON.stringify({robot_count:s})}),setAutoAssign:s=>ut("/v2/auto-assign",{method:"POST",body:JSON.stringify({enabled:s})}),addRobot:s=>ut("/v2/robots/add",{method:"POST",body:JSON.stringify(s??{})}),removeRobot:s=>ut("/v2/robots/remove",{method:"POST",body:JSON.stringify({robot_id:s})}),setRobotEstop:(s,e)=>ut(`/v2/robots/${encodeURIComponent(s)}/estop`,{method:"POST",body:JSON.stringify({active:e})}),triggerEstop:s=>ut("/v2/estop",{method:"POST",body:JSON.stringify({reason:s})}),releaseEstop:()=>ut("/v2/estop/release",{method:"POST",body:JSON.stringify({})}),createTask:s=>ut("/v2/tasks",{method:"POST",body:JSON.stringify(s)}),generateTasks:(s=6)=>ut("/v2/tasks/generate",{method:"POST",body:JSON.stringify({count:s})}),clearTasks:()=>ut("/v2/tasks/clear",{method:"POST",body:JSON.stringify({})}),setAlgorithm:s=>ut("/v2/routing/algorithm",{method:"POST",body:JSON.stringify({algorithm:s})}),compareRoutes:(s,e)=>ut("/v2/routing/compare",{method:"POST",body:JSON.stringify({start:s,goal:e})}),addObstacle:s=>ut("/v2/obstacles",{method:"POST",body:JSON.stringify(s)}),deleteObstacle:s=>ut(`/v2/obstacles/${encodeURIComponent(s)}`,{method:"DELETE"}),getInventory:s=>{const e=new URLSearchParams;s!=null&&s.search&&e.set("search",s.search),s!=null&&s.low_stock&&e.set("low_stock","true");const t=e.toString();return ut(`/v2/inventory${t?`?${t}`:""}`)},addInventoryItem:s=>ut("/v2/inventory/items",{method:"POST",body:JSON.stringify(s)}),replenishItem:(s,e=20)=>ut("/v2/inventory/replenish",{method:"POST",body:JSON.stringify({sku:s,quantity:e})}),sendAssistant:s=>ut("/v2/assistant",{method:"POST",body:JSON.stringify({prompt:s})}),runScenario:s=>ut("/v2/scenarios/run",{method:"POST",body:JSON.stringify({scenario_id:s})}),getReplayFrames:(s=180)=>ut(`/v2/replay/frames?limit=${s}`),getSnapshots:()=>ut("/v2/snapshots"),saveSnapshot:s=>ut("/v2/snapshots",{method:"POST",body:JSON.stringify({name:s})}),restoreSnapshot:s=>ut(`/v2/snapshots/${encodeURIComponent(s)}/restore`,{method:"POST",body:JSON.stringify({})}),deleteSnapshot:s=>ut(`/v2/snapshots/${encodeURIComponent(s)}`,{method:"DELETE"}),getCoordination:()=>ut("/v2/coordination"),reassignStalled:()=>ut("/v2/coordination/reassign",{method:"POST",body:JSON.stringify({})}),getMaintenance:()=>ut("/v2/maintenance"),simulateFault:(s,e)=>ut("/v2/maintenance/fault",{method:"POST",body:JSON.stringify({robot_id:s,fault_kind:e})}),scheduleMaintenance:(s,e,t)=>ut("/v2/maintenance/schedule",{method:"POST",body:JSON.stringify({robot_id:s,task_type:e,note:t})}),startMaintenance:s=>ut(`/v2/maintenance/${encodeURIComponent(s)}/start`,{method:"POST",body:JSON.stringify({})}),completeMaintenance:s=>ut(`/v2/maintenance/${encodeURIComponent(s)}/complete`,{method:"POST",body:JSON.stringify({})}),getOptimization:()=>ut("/v2/optimization"),applyPriorityOpt:()=>ut("/v2/optimization/apply-priority",{method:"POST",body:JSON.stringify({})}),getOmsOrders:()=>ut("/v2/oms/orders"),createOmsOrder:s=>ut("/v2/oms/orders",{method:"POST",body:JSON.stringify(s)}),cancelOmsOrder:s=>ut(`/v2/oms/orders/${encodeURIComponent(s)}/cancel`,{method:"POST",body:JSON.stringify({})}),retryOmsOrder:s=>ut(`/v2/oms/orders/${encodeURIComponent(s)}/retry`,{method:"POST",body:JSON.stringify({})}),getCustomScenarios:()=>ut("/v2/builder/scenarios"),saveCustomScenario:s=>ut("/v2/builder/scenarios",{method:"POST",body:JSON.stringify(s)}),runCustomScenario:s=>ut("/v2/builder/run",{method:"POST",body:JSON.stringify(s)}),deleteCustomScenario:s=>ut(`/v2/builder/scenarios/${encodeURIComponent(s)}`,{method:"DELETE"}),analyticsCsvUrl:`${yg}/v2/analytics/export`},jm=s=>{let e;const t=new Set,r=(g,v)=>{const _=typeof g=="function"?g(e):g;if(!Object.is(_,e)){const y=e;e=v??(typeof _!="object"||_===null)?_:Object.assign({},e,_),t.forEach(M=>M(e,y))}},o=()=>e,u={setState:r,getState:o,getInitialState:()=>h,subscribe:g=>(t.add(g),()=>t.delete(g))},h=e=s(r,o,u);return u},P_=(s=>s?jm(s):jm),L_=s=>s;function D_(s,e=L_){const t=ha.useSyncExternalStore(s.subscribe,ha.useCallback(()=>e(s.getState()),[s,e]),()=>e(s.getInitialState()));return ha.useDebugValue(t),t}const Vm=s=>{const e=P_(s),t=r=>D_(e,r);return Object.assign(t,e),t},I_=(s=>s?Vm(s):Vm),Le=I_(s=>({state:null,connected:!1,error:null,activeTab:"overview",drawerOpen:!0,selectedRobotId:null,cameraMode:"perspective",showRoutes:!0,showLabels:!0,showCollisions:!0,showHeatmap:!0,resetCameraSignal:0,compareResult:null,inventoryItems:[],inventoryAlerts:[],inventoryMovements:[],replayMode:!1,replayFrame:null,assistantMessages:[{id:"welcome",role:"assistant",mode:"local_rule_parser",intent:"ready",text:"Warehouse Robotics AI 2.0 Assistant ready (local deterministic rule parser — no fabricated LLM claims). Try asking: 'Which robot is currently idle?', 'Show all robots with low battery', 'Create a delivery task for Package 102', or 'Optimize the warehouse routes'.",ts:Date.now()}],toast:null,setState:e=>s({state:e,connected:!0,error:null}),setConnected:(e,t=null)=>s({connected:e,error:t}),setActiveTab:e=>s({activeTab:e,drawerOpen:!0}),setDrawerOpen:e=>s({drawerOpen:e}),selectRobot:(e,t=!1)=>s(r=>({selectedRobotId:e,cameraMode:t&&e?"follow":r.cameraMode})),setCameraMode:e=>s({cameraMode:e}),toggleRoutes:()=>s(e=>({showRoutes:!e.showRoutes})),toggleLabels:()=>s(e=>({showLabels:!e.showLabels})),toggleCollisions:()=>s(e=>({showCollisions:!e.showCollisions})),toggleHeatmap:()=>s(e=>({showHeatmap:!e.showHeatmap})),triggerResetCamera:()=>s(e=>({resetCameraSignal:e.resetCameraSignal+1,cameraMode:"perspective"})),setCompareResult:e=>s({compareResult:e}),setInventory:(e,t,r)=>s({inventoryItems:e,inventoryAlerts:t,inventoryMovements:r}),pushAssistantMessage:e=>s(t=>({assistantMessages:[...t.assistantMessages.slice(-40),e]})),setReplay:(e,t)=>s({replayMode:e,replayFrame:t}),showToast:e=>{s({toast:e}),window.setTimeout(()=>{s(t=>t.toast===e?{toast:null}:t)},3200)}}));function U_(){const s=Le(u=>u.state),[e,t]=Oe.useState("all");if(!s)return m.jsx("div",{className:"p-3 text-xs text-slate-400",children:"Loading analytics…"});const r=s.analytics,o=Math.max(10,...r.congestion_by_aisle.map(u=>u.score)),l=Math.max(1,...r.throughput_timeline.map(u=>u.completed)),d=(r.historical_trends??[]).filter(u=>e==="60s"?u.sim_time>=r.sim_time-60:e==="300s"?u.sim_time>=r.sim_time-300:!0);return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"flex items-center justify-between gap-2",children:[m.jsx("div",{className:"flex gap-1",children:["all","60s","300s"].map(u=>m.jsx("button",{type:"button",onClick:()=>t(u),className:`rounded px-2 py-0.5 font-mono text-[10px] ${e===u?"bg-cyan-500/25 text-cyan-200":"bg-slate-900 text-slate-400 hover:text-slate-200"}`,children:u==="all"?"All":u},u))}),m.jsxs("a",{href:nt.analyticsCsvUrl,download:"warehouse_analytics.csv",className:"flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[10px] font-semibold text-emerald-300 hover:bg-emerald-500/25",children:[m.jsx(dg,{className:"h-3 w-3"})," Export CSV"]})]}),m.jsx("div",{className:"grid grid-cols-2 gap-1.5",children:[{k:"Throughput / hr",v:`${r.throughput_per_hour}`,c:"text-cyan-300"},{k:"Avg Delivery",v:`${r.avg_delivery_time_s}s`,c:"text-emerald-300"},{k:"Utilization",v:`${r.fleet_utilization_pct}%`,c:"text-blue-300"},{k:"Robot Uptime",v:`${r.avg_uptime_pct??100}%`,c:"text-emerald-300"},{k:"Delivery Success",v:`${r.delivery_success_rate_pct??100}%`,c:"text-cyan-200"},{k:"Fulfillment Eff.",v:`${r.order_fulfillment_efficiency_pct??100}%`,c:"text-purple-300"},{k:"Energy Used",v:`${r.total_energy_wh} Wh`,c:"text-amber-300"},{k:"Route Efficiency",v:`${r.route_efficiency_pct}%`,c:"text-emerald-300"}].map(u=>m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2",children:[m.jsx("div",{className:"text-[9px] uppercase tracking-wider text-slate-400",children:u.k}),m.jsx("div",{className:`mt-0.5 font-mono text-sm font-bold ${u.c}`,children:u.v})]},u.k))}),d.length>=2&&m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsxs("div",{className:"mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300",children:["Historical Efficiency Trend (",d.length," samples)"]}),m.jsx("div",{className:"flex h-16 items-end gap-0.5",children:d.map((u,h)=>m.jsx("div",{className:"flex-1 rounded-t bg-cyan-400/70",style:{height:`${Math.max(4,u.efficiency_pct/100*56)}px`},title:`t=${u.sim_time}s · eff=${u.efficiency_pct}% · util=${u.utilization_pct}%`},h))})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300",children:"Completions per Sim Minute"}),m.jsx("div",{className:"flex h-20 items-end gap-1",children:r.throughput_timeline.map(u=>m.jsxs("div",{className:"flex flex-1 flex-col items-center gap-0.5",children:[m.jsx("div",{className:"w-full rounded-t bg-gradient-to-t from-blue-600 to-cyan-400",style:{height:`${Math.max(3,u.completed/l*60)}px`}}),m.jsx("span",{className:"font-mono text-[8px] text-slate-500",children:u.label})]},u.label))})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300",children:"Aisle Congestion Analysis"}),m.jsx("div",{className:"space-y-1",children:r.congestion_by_aisle.slice(0,5).map(u=>m.jsxs("div",{children:[m.jsxs("div",{className:"flex justify-between text-[10px]",children:[m.jsx("span",{className:"text-slate-300",children:u.aisle}),m.jsx("span",{className:"font-mono text-slate-400",children:u.score.toFixed(1)})]}),m.jsx("div",{className:"mt-0.5 h-1.5 overflow-hidden rounded-full bg-slate-800",children:m.jsx("div",{className:u.score>65?"h-full bg-rose-500":u.score>35?"h-full bg-amber-400":"h-full bg-cyan-400",style:{width:`${u.score/o*100}%`}})})]},u.aisle))})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-300",children:"Robot Performance Comparison"}),m.jsx("div",{className:"scrollbar-thin max-h-44 overflow-auto",children:m.jsxs("table",{className:"w-full text-left font-mono text-[9px]",children:[m.jsx("thead",{className:"text-slate-500",children:m.jsxs("tr",{children:[m.jsx("th",{className:"py-1",children:"AMR"}),m.jsx("th",{children:"Done"}),m.jsx("th",{children:"Dist"}),m.jsx("th",{children:"Wh"}),m.jsx("th",{children:"Hlth"}),m.jsx("th",{children:"Up%"})]})}),m.jsx("tbody",{className:"divide-y divide-slate-800/60 text-slate-300",children:(r.robot_comparison??[]).map(u=>m.jsxs("tr",{children:[m.jsx("td",{className:"py-1 font-semibold text-cyan-300",children:u.robot_id}),m.jsx("td",{children:u.completed_tasks}),m.jsxs("td",{children:[u.distance_m,"m"]}),m.jsx("td",{children:u.energy_wh}),m.jsx("td",{children:u.health_score}),m.jsxs("td",{className:"text-emerald-300",children:[u.uptime_pct,"%"]})]},u.robot_id))})]})})]})]})}const O_=["Which robot is currently idle?","Show all robots with low battery","Assign the nearest robot to Shelf A","Create a delivery task for Package 102","Optimize the warehouse routes","Which aisle has the highest congestion?","Show completed tasks","Show low stock alerts"];function k_(){const s=Le(u=>u.assistantMessages),e=Le(u=>u.pushAssistantMessage),[t,r]=Oe.useState(""),[o,l]=Oe.useState(!1),d=async u=>{const h=u.trim();if(!(!h||o)){e({id:`u-${Date.now()}`,role:"user",text:h,ts:Date.now()}),r(""),l(!0);try{const g=await nt.sendAssistant(h);e({id:`a-${Date.now()}`,role:"assistant",text:g.message,intent:g.intent,mode:g.mode,actions:g.actions,ts:Date.now()})}catch(g){e({id:`e-${Date.now()}`,role:"assistant",text:`Command error: ${g instanceof Error?g.message:String(g)}`,intent:"error",ts:Date.now()})}finally{l(!1)}}};return m.jsxs("div",{className:"flex h-[540px] flex-col gap-2 text-xs",children:[m.jsxs("div",{className:"flex items-center justify-between rounded border border-cyan-500/25 bg-cyan-950/20 px-2.5 py-1.5 text-[10px]",children:[m.jsxs("span",{className:"flex items-center gap-1.5 font-semibold text-cyan-300",children:[m.jsx(Xh,{className:"h-3 w-3"})," Local Rule-Based Command Parser"]}),m.jsx("span",{className:"font-mono text-slate-400",children:"real actions"})]}),m.jsx("div",{className:"flex flex-wrap gap-1",children:O_.map(u=>m.jsx("button",{type:"button",onClick:()=>d(u),className:"rounded border border-slate-700/80 bg-slate-900/70 px-2 py-0.5 text-[10px] text-slate-300 hover:border-cyan-400/50 hover:text-cyan-200",children:u},u))}),m.jsx("div",{className:"scrollbar-thin flex-1 space-y-2 overflow-y-auto rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:s.map(u=>{var h;return m.jsxs("div",{className:`rounded-lg p-2 text-[11px] leading-relaxed ${u.role==="user"?"ml-6 border border-blue-500/35 bg-blue-500/15 text-blue-100":"mr-4 border border-slate-700/80 bg-slate-900/80 text-slate-200"}`,children:[m.jsx("div",{children:u.text}),u.role==="assistant"&&u.intent&&m.jsxs("div",{className:"mt-1 flex flex-wrap gap-1 font-mono text-[9px] text-slate-500",children:[m.jsxs("span",{className:"rounded bg-slate-800 px-1 py-0.5 text-cyan-400",children:["intent:",u.intent]}),(h=u.actions)==null?void 0:h.map(g=>m.jsx("span",{className:"rounded bg-emerald-500/15 px-1 py-0.5 text-emerald-300",children:g},g))]})]},u.id)})}),m.jsxs("form",{onSubmit:u=>{u.preventDefault(),d(t)},className:"flex gap-1.5",children:[m.jsx("input",{value:t,onChange:u=>r(u.target.value),placeholder:"Ask or command the warehouse…",className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"}),m.jsx("button",{type:"submit",disabled:o,className:"flex items-center gap-1 rounded bg-cyan-500/25 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/35 disabled:opacity-50",children:m.jsx(T_,{className:"h-3.5 w-3.5"})})]})]})}function F_(){const s=Le(U=>U.showToast),[e,t]=Oe.useState([]),[r,o]=Oe.useState("Custom Peak Ops"),[l,d]=Oe.useState(8),[u,h]=Oe.useState(85),[g,v]=Oe.useState("congestion_astar"),[_,y]=Oe.useState(32),[M,E]=Oe.useState(22),[w,S]=Oe.useState(!0),[p,N]=Oe.useState(!1),[C,T]=Oe.useState(6),B=Oe.useCallback(async()=>{try{const U=await nt.getCustomScenarios();t(U.scenarios)}catch{}},[]);Oe.useEffect(()=>{B()},[B]);const O=()=>({name:r.trim()||"Custom Scenario",width_m:_,depth_m:M,algorithm:g,sim_speed:2,robots:Array.from({length:l},(U,P)=>({robot_id:`amr_${String(P+1).padStart(2,"0")}`,at_node:"",battery:Math.max(.1,Math.min(1,u/100))})),shelves:w?[{label:"Custom Rack X",x:-10.5,y:0}]:[],obstacles:p?[{label:"Builder Hazard",edge_ids:["e_bmid_bme"],node_ids:[]}]:[],tasks:Array.from({length:C},(U,P)=>({pickup_node:`pick_${P%4+1}`,dropoff_node:`drop_${(P+1)%4+1}`,priority:P%3,sku:`SKU-10${P%8+1}`}))}),I=U=>{const P=new Blob([JSON.stringify(U,null,2)],{type:"application/json"}),b=URL.createObjectURL(P),z=document.createElement("a");z.href=b,z.download=`${U.name.toLowerCase().replace(/\s+/g,"_")}.json`,z.click(),URL.revokeObjectURL(b)};return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"space-y-2 rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsx("div",{className:"text-[11px] font-semibold uppercase tracking-wider text-cyan-300",children:"Custom Scenario Builder"}),m.jsx("input",{value:r,onChange:U=>o(U.target.value),placeholder:"Scenario name",className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"}),m.jsxs("div",{className:"grid grid-cols-2 gap-2 text-[10px]",children:[m.jsxs("label",{children:[m.jsxs("span",{className:"text-slate-400",children:["Robots (",l,")"]}),m.jsx("input",{type:"range",min:1,max:24,value:l,onChange:U=>d(Number(U.target.value)),className:"w-full accent-cyan-400"})]}),m.jsxs("label",{children:[m.jsxs("span",{className:"text-slate-400",children:["Battery (",u,"%)"]}),m.jsx("input",{type:"range",min:15,max:100,value:u,onChange:U=>h(Number(U.target.value)),className:"w-full accent-emerald-400"})]}),m.jsxs("label",{children:[m.jsx("span",{className:"text-slate-400",children:"Width (m)"}),m.jsx("input",{type:"number",min:16,max:80,value:_,onChange:U=>y(Number(U.target.value)),className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono"})]}),m.jsxs("label",{children:[m.jsx("span",{className:"text-slate-400",children:"Depth (m)"}),m.jsx("input",{type:"number",min:12,max:60,value:M,onChange:U=>E(Number(U.target.value)),className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono"})]})]}),m.jsxs("div",{className:"grid grid-cols-2 gap-2",children:[m.jsxs("select",{value:g,onChange:U=>v(U.target.value),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]",children:[m.jsx("option",{value:"astar",children:"astar"}),m.jsx("option",{value:"dijkstra",children:"dijkstra"}),m.jsx("option",{value:"congestion_astar",children:"congestion_astar"})]}),m.jsx("input",{type:"number",min:0,max:25,value:C,onChange:U=>T(Number(U.target.value)),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]",placeholder:"Tasks"})]}),m.jsxs("div",{className:"flex gap-3 text-[10px] text-slate-300",children:[m.jsxs("label",{className:"flex items-center gap-1",children:[m.jsx("input",{type:"checkbox",checked:w,onChange:U=>S(U.target.checked),className:"accent-cyan-400"})," Custom Shelf"]}),m.jsxs("label",{className:"flex items-center gap-1",children:[m.jsx("input",{type:"checkbox",checked:p,onChange:U=>N(U.target.checked),className:"accent-orange-400"})," Dynamic Obstacle"]})]}),m.jsxs("div",{className:"flex gap-1.5 pt-1",children:[m.jsxs("button",{type:"button",onClick:()=>nt.runCustomScenario(O()).then(()=>s(`Running '${r}'`)),className:"flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-100",children:[m.jsx(Mc,{className:"h-3.5 w-3.5"})," Run"]}),m.jsxs("button",{type:"button",onClick:()=>nt.saveCustomScenario(O()).then(()=>{s("Scenario saved"),B()}),className:"flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1.5 text-emerald-200",children:[m.jsx(w_,{className:"h-3.5 w-3.5"})," Save"]}),m.jsx("button",{type:"button",onClick:()=>I(O()),className:"rounded border border-slate-700 px-2 py-1.5 text-slate-300 hover:border-cyan-400",title:"Export JSON",children:m.jsx(dg,{className:"h-3.5 w-3.5"})})]})]}),m.jsx("div",{className:"space-y-1.5",children:e.map(U=>m.jsxs("div",{className:"flex items-center justify-between rounded-lg border border-slate-800 bg-[#080d16] p-2",children:[m.jsxs("div",{children:[m.jsx("div",{className:"font-semibold text-slate-100",children:U.name}),m.jsxs("div",{className:"font-mono text-[9px] text-slate-400",children:[U.robots.length," AMRs · ",U.tasks.length," tasks · ",U.width_m,"×",U.depth_m,"m"]})]}),m.jsxs("div",{className:"flex gap-1",children:[m.jsx("button",{type:"button",onClick:()=>nt.runCustomScenario(U).then(()=>s(`Loaded '${U.name}'`)),className:"rounded bg-cyan-500/20 px-2 py-1 text-[10px] text-cyan-200",children:"Load"}),m.jsx("button",{type:"button",onClick:()=>U.id&&nt.deleteCustomScenario(U.id).then(B),className:"p-1 text-slate-500 hover:text-rose-400",children:m.jsx(_o,{className:"h-3.5 w-3.5"})})]})]},U.id))})]})}function z_(){const s=Le(o=>o.state),e=Le(o=>o.showToast),t=s==null?void 0:s.coordination;if(!t)return m.jsx("div",{className:"p-3 text-xs text-slate-400",children:"Loading coordination telemetry…"});const r=async()=>{const o=await nt.reassignStalled();e(`Reassigned ${o.count} stalled task(s)`)};return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"grid grid-cols-2 gap-2",children:[m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"text-[10px] uppercase text-slate-400",children:"Shared Map"}),m.jsxs("div",{className:"mt-0.5 font-mono text-base font-bold text-cyan-300",children:["v",t.shared_map_version]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"text-[10px] uppercase text-slate-400",children:"Intersections"}),m.jsx("div",{className:"mt-0.5 font-mono text-base font-bold text-blue-300",children:t.intersection_count})]})]}),m.jsxs("button",{type:"button",onClick:r,className:"flex w-full items-center justify-center gap-1.5 rounded border border-cyan-500/40 bg-cyan-500/15 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-500/25",children:[m.jsx(Gh,{className:"h-3.5 w-3.5"})," Dynamic Task Reassignment"]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-300",children:[m.jsx(xg,{className:"h-3.5 w-3.5"})," Predicted Conflicts (3-Step Horizon)"]}),m.jsxs("div",{className:"space-y-1.5",children:[t.predicted_conflicts.slice(0,6).map(o=>m.jsxs("div",{className:"rounded border border-amber-500/30 bg-amber-950/15 px-2 py-1.5 font-mono text-[10px]",children:[m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"font-semibold text-amber-200",children:o.node_id}),m.jsx("span",{className:o.risk==="high"?"text-rose-400":"text-amber-300",children:o.risk.toUpperCase()})]}),m.jsxs("div",{className:"text-slate-400",children:["Winner: ",m.jsx("span",{className:"text-emerald-300",children:o.winner})," · ",o.contenders.map(l=>`${l.robot_id}(P${l.priority})`).join(", ")]})]},o.node_id)),t.predicted_conflicts.length===0&&m.jsx("div",{className:"text-[11px] text-emerald-400/80",children:"No near-horizon path conflicts predicted."})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:[m.jsx(hg,{className:"h-3.5 w-3.5 text-cyan-400"})," Active Intersection Priority Tokens"]}),m.jsxs("div",{className:"flex flex-wrap gap-1.5",children:[t.active_intersection_tokens.map(o=>m.jsxs("span",{className:"rounded border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-slate-300",children:[o.node_id,": ",m.jsx("strong",{className:"text-cyan-300",children:o.holder})]},o.node_id)),t.active_intersection_tokens.length===0&&m.jsx("span",{className:"text-[11px] text-slate-500",children:"All intersections clear."})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:[m.jsx(E_,{className:"h-3.5 w-3.5 text-emerald-400"})," Fleet V2X Comms Log (Simulated)"]}),m.jsxs("div",{className:"scrollbar-thin max-h-48 space-y-1 overflow-y-auto pr-1 font-mono text-[10px]",children:[t.comms_log.map((o,l)=>m.jsxs("div",{className:"rounded border border-slate-800/80 bg-slate-900/50 px-2 py-1",children:[m.jsxs("div",{className:"flex justify-between text-[9px]",children:[m.jsx("span",{className:"text-cyan-400",children:o.type}),m.jsxs("span",{className:"text-slate-500",children:["t=",o.t,"s"]})]}),m.jsxs("div",{className:"text-slate-300",children:[o.from," → ",o.to,": ",o.summary]})]},l)),t.comms_log.length===0&&m.jsx("div",{className:"text-[11px] text-slate-500",children:"No coordination messages yet."})]})]})]})}const Qi={IDLE:"#64748b",ASSIGNED:"#38bdf8",NAVIGATING:"#00d8ff",PICKING:"#a855f7",TRANSPORTING:"#3b82f6",DELIVERING:"#10b981",COMPLETED:"#22c55e",CHARGING:"#f59e0b",WAITING:"#eab308",EMERGENCY_STOP:"#ef4444",OBSTACLE_AVOIDANCE:"#f97316",ERROR:"#dc2626"};function B_(){const s=Le(l=>l.state),e=Le(l=>l.selectedRobotId),t=Le(l=>l.selectRobot),r=Le(l=>l.showToast);if(!s)return null;const o=s.robots.find(l=>l.robot_id===e)??null;return m.jsxs("div",{className:"space-y-3",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsxs("span",{className:"text-xs text-slate-400",children:["Fleet Size: ",m.jsx("strong",{className:"font-mono text-cyan-300",children:s.robots.length})," / 30"]}),m.jsxs("div",{className:"flex gap-1.5",children:[m.jsxs("button",{type:"button",onClick:()=>nt.addRobot().then(l=>r(`Added ${l.robot_id}`)),className:"flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/25",children:[m.jsx(Ec,{className:"h-3 w-3"})," Add AMR"]}),m.jsxs("button",{type:"button",onClick:()=>nt.removeRobot().then(()=>r("Removed AMR")).catch(l=>r(l.message)),className:"flex items-center gap-1 rounded border border-slate-700 bg-slate-800/60 px-2 py-1 text-[11px] text-slate-300 hover:border-rose-500/40 hover:text-rose-300",children:[m.jsx(_o,{className:"h-3 w-3"})," Remove"]})]})]}),o&&m.jsxs("div",{className:"rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-3 text-xs",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsx("div",{className:"font-mono text-sm font-bold text-cyan-200",children:o.robot_id}),m.jsx("span",{className:"rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold",style:{backgroundColor:`${Qi[o.status]}22`,color:Qi[o.status],border:`1px solid ${Qi[o.status]}66`},children:o.status})]}),m.jsxs("div",{className:"mt-2 grid grid-cols-2 gap-x-3 gap-y-1 font-mono text-[11px]",children:[m.jsxs("span",{className:"text-slate-400",children:["Node: ",m.jsx("span",{className:"text-slate-100",children:o.at_node})]}),m.jsxs("span",{className:"text-slate-400",children:["Dest: ",m.jsx("span",{className:"text-slate-100",children:o.destination||"—"})]}),m.jsxs("span",{className:"text-slate-400",children:["Speed: ",m.jsxs("span",{className:"text-cyan-300",children:[o.speed_mps," m/s"]})]}),m.jsxs("span",{className:"text-slate-400",children:["Load: ",m.jsxs("span",{className:"text-slate-100",children:[o.load_kg,"/",o.load_capacity_kg," kg"]})]}),m.jsxs("span",{className:"text-slate-400",children:["Dist: ",m.jsxs("span",{className:"text-slate-100",children:[o.distance_traveled_m," m"]})]}),m.jsxs("span",{className:"text-slate-400",children:["Energy: ",m.jsxs("span",{className:"text-amber-300",children:[o.energy_consumed_wh," Wh"]})]}),m.jsxs("span",{className:"text-slate-400",children:["SKU: ",m.jsx("span",{className:"text-slate-100",children:o.carried_sku||"—"})]}),m.jsxs("span",{className:"text-slate-400",children:["ETA: ",m.jsx("span",{className:"text-emerald-300",children:o.eta_seconds!==null?`${o.eta_seconds}s`:"—"})]})]}),m.jsxs("div",{className:"mt-2.5 flex gap-1.5",children:[m.jsxs("button",{type:"button",onClick:()=>t(o.robot_id,!0),className:"flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/20 py-1 text-[11px] text-cyan-200 hover:bg-cyan-500/30",children:[m.jsx(p_,{className:"h-3 w-3"})," Follow Cam"]}),m.jsxs("button",{type:"button",onClick:()=>nt.setRobotEstop(o.robot_id,!o.estop).then(()=>r(`${o.robot_id} ${o.estop?"resumed":"e-stopped"}`)),className:`flex flex-1 items-center justify-center gap-1 rounded py-1 text-[11px] ${o.estop?"bg-emerald-500/20 text-emerald-300":"bg-rose-500/20 text-rose-300"}`,children:[m.jsx(Vh,{className:"h-3 w-3"})," ",o.estop?"Clear E-Stop":"E-Stop"]})]}),o.task_history.length>0&&m.jsxs("div",{className:"mt-2.5 border-t border-slate-800 pt-2",children:[m.jsx("div",{className:"mb-1 text-[10px] uppercase tracking-wider text-slate-400",children:"Task History"}),m.jsx("div",{className:"space-y-1",children:o.task_history.slice(0,4).map(l=>m.jsxs("div",{className:"flex justify-between font-mono text-[10px] text-slate-300",children:[m.jsxs("span",{children:[l.order_id," (",l.pickup_node,"→",l.dropoff_node,")"]}),m.jsxs("span",{className:"text-emerald-400",children:[l.duration_s,"s"]})]},l.order_id))})]})]}),m.jsx("div",{className:"scrollbar-thin max-h-[420px] space-y-1.5 overflow-y-auto pr-1",children:s.robots.map(l=>{const d=e===l.robot_id,u=Qi[l.status]??"#64748b",h=l.battery_pct<25?"bg-rose-500":l.battery_pct<45?"bg-amber-400":"bg-emerald-400";return m.jsxs("div",{onClick:()=>t(l.robot_id),className:`cursor-pointer rounded-lg border p-2 transition ${d?"border-cyan-400/70 bg-cyan-500/10":"border-slate-800/90 bg-[#080d16] hover:border-slate-700"}`,children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsxs("div",{className:"flex items-center gap-2",children:[m.jsx("span",{className:"h-2 w-2 rounded-full",style:{backgroundColor:u,boxShadow:`0 0 6px ${u}`}}),m.jsx("span",{className:"font-mono text-xs font-semibold text-slate-100",children:l.robot_id}),m.jsxs("span",{className:"font-mono text-[10px] text-slate-500",children:["@",l.at_node]})]}),m.jsx("span",{className:"font-mono text-[9px] uppercase tracking-wider",style:{color:u},children:l.status.replace("_"," ")})]}),m.jsxs("div",{className:"mt-1.5 flex items-center gap-2",children:[m.jsx(a_,{className:"h-3 w-3 text-slate-500"}),m.jsx("div",{className:"h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800",children:m.jsx("div",{className:`h-full transition-all ${h}`,style:{width:`${l.battery_pct}%`}})}),m.jsxs("span",{className:"w-10 text-right font-mono text-[10px] text-slate-300",children:[l.battery_pct,"%"]})]}),l.current_order_id&&m.jsxs("div",{className:"mt-1 flex justify-between font-mono text-[10px] text-slate-400",children:[m.jsxs("span",{children:[l.current_order_id," ",l.carried_sku?`· ${l.carried_sku}`:""]}),m.jsxs("span",{className:"text-cyan-300",children:["→ ",l.destination]})]})]},l.robot_id)})})]})}function H_(){const s=Le(b=>b.state),e=Le(b=>b.inventoryItems),t=Le(b=>b.inventoryAlerts),r=Le(b=>b.inventoryMovements),o=Le(b=>b.setInventory),l=Le(b=>b.showToast),[d,u]=Oe.useState(""),[h,g]=Oe.useState(!1),[v,_]=Oe.useState("catalog"),[y,M]=Oe.useState(!1),[E,w]=Oe.useState(""),[S,p]=Oe.useState(""),[N,C]=Oe.useState("pick_1"),[T,B]=Oe.useState(25),O=Oe.useCallback(async()=>{try{const b=await nt.getInventory({search:d,low_stock:h});o(b.items,b.alerts,b.movements)}catch{}},[d,h,o]);Oe.useEffect(()=>{O();const b=window.setInterval(O,3e3);return()=>window.clearInterval(b)},[O]);const I=async b=>{await nt.replenishItem(b,20),l(`Replenished ${b} (+20 units)`),O()},U=async b=>{if(b.preventDefault(),!(!E.trim()||!S.trim()))try{await nt.addInventoryItem({sku:E.trim(),name:S.trim(),category:"General",location_node:N,shelf_code:`Rack ${N.toUpperCase()}`,quantity:T,min_threshold:8,max_capacity:100,unit_weight_kg:3}),l(`Registered ${E.trim().toUpperCase()}`),w(""),p(""),M(!1),O()}catch(z){l(`Error: ${z instanceof Error?z.message:String(z)}`)}},P=(s==null?void 0:s.facility.nodes.map(b=>b.id))??["pick_1"];return m.jsxs("div",{className:"space-y-3",children:[t.length>0&&m.jsxs("div",{className:"flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-2.5 py-2 text-[11px] text-rose-200",children:[m.jsx(vg,{className:"h-4 w-4 shrink-0 text-rose-400"}),m.jsxs("span",{children:[m.jsx("strong",{children:t.length})," low-stock alert(s): ",t.map(b=>b.sku).slice(0,4).join(", ")]})]}),m.jsxs("div",{className:"flex items-center gap-1.5",children:[m.jsxs("div",{className:"relative flex-1",children:[m.jsx(b_,{className:"absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500"}),m.jsx("input",{value:d,onChange:b=>u(b.target.value),placeholder:"Search SKU, name, barcode, shelf…",className:"w-full rounded border border-slate-700 bg-slate-900 py-1.5 pl-7 pr-2 text-xs text-slate-100 placeholder:text-slate-500"})]}),m.jsx("button",{type:"button",onClick:()=>M(b=>!b),className:"rounded border border-cyan-500/40 bg-cyan-500/15 p-1.5 text-cyan-300 hover:bg-cyan-500/25",title:"Register new SKU",children:m.jsx(Ec,{className:"h-3.5 w-3.5"})}),m.jsx("button",{type:"button",onClick:O,className:"rounded border border-slate-700 p-1.5 text-slate-300 hover:border-cyan-500/40",title:"Refresh inventory",children:m.jsx(Gh,{className:"h-3.5 w-3.5"})})]}),y&&m.jsxs("form",{onSubmit:U,className:"space-y-1.5 rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-2.5 text-[11px]",children:[m.jsx("div",{className:"font-semibold text-cyan-200",children:"Register New SKU"}),m.jsxs("div",{className:"grid grid-cols-2 gap-1.5",children:[m.jsx("input",{value:E,onChange:b=>w(b.target.value),placeholder:"SKU-113",required:!0,className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]"}),m.jsx("input",{value:T,type:"number",min:1,max:100,onChange:b=>B(Number(b.target.value)),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]"})]}),m.jsx("input",{value:S,onChange:b=>p(b.target.value),placeholder:"Item description",required:!0,className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-[11px]"}),m.jsxs("div",{className:"flex gap-1.5",children:[m.jsx("select",{value:N,onChange:b=>C(b.target.value),className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:P.map(b=>m.jsx("option",{value:b,children:b},b))}),m.jsx("button",{type:"submit",className:"rounded bg-cyan-500/25 px-3 py-1 font-semibold text-cyan-100 hover:bg-cyan-500/35",children:"Save"})]})]}),m.jsxs("div",{className:"flex items-center justify-between text-[11px]",children:[m.jsxs("div",{className:"flex gap-1",children:[m.jsxs("button",{type:"button",onClick:()=>_("catalog"),className:`rounded px-2 py-1 ${v==="catalog"?"bg-cyan-500/20 text-cyan-200":"text-slate-400 hover:bg-slate-800"}`,children:["Catalog (",e.length,")"]}),m.jsxs("button",{type:"button",onClick:()=>_("ledger"),className:`rounded px-2 py-1 ${v==="ledger"?"bg-cyan-500/20 text-cyan-200":"text-slate-400 hover:bg-slate-800"}`,children:["Movements (",r.length,")"]})]}),v==="catalog"&&m.jsxs("label",{className:"flex cursor-pointer items-center gap-1.5 text-[10px] text-slate-400",children:[m.jsx("input",{type:"checkbox",checked:h,onChange:b=>g(b.target.checked),className:"accent-rose-500"}),"Low stock only"]})]}),v==="catalog"?m.jsx("div",{className:"scrollbar-thin max-h-[430px] space-y-1.5 overflow-y-auto pr-1",children:e.map(b=>m.jsxs("div",{className:`rounded-lg border p-2 text-xs ${b.low_stock?"border-rose-500/45 bg-rose-950/15":"border-slate-800/90 bg-[#080d16]"}`,children:[m.jsxs("div",{className:"flex items-start justify-between gap-2",children:[m.jsxs("div",{children:[m.jsxs("div",{className:"flex items-center gap-1.5",children:[m.jsx("span",{className:"font-mono font-semibold text-cyan-300",children:b.sku}),m.jsx("span",{className:"rounded bg-slate-800 px-1 py-0.5 font-mono text-[9px] text-slate-400",children:b.shelf_code}),b.low_stock&&m.jsx("span",{className:"rounded bg-rose-500/25 px-1 py-0.5 text-[9px] font-semibold text-rose-300",children:"LOW"})]}),m.jsx("div",{className:"mt-0.5 text-[11px] text-slate-200",children:b.name}),m.jsxs("div",{className:"font-mono text-[9px] text-slate-500",children:[b.barcode," · ",b.location_node," · ",b.unit_weight_kg,"kg"]})]}),m.jsxs("button",{type:"button",onClick:()=>I(b.sku),className:"flex shrink-0 items-center gap-1 rounded border border-emerald-500/35 bg-emerald-500/15 px-1.5 py-1 text-[10px] text-emerald-300 hover:bg-emerald-500/25",title:"Replenish +20 units",children:[m.jsx(S_,{className:"h-3 w-3"})," +20"]})]}),m.jsxs("div",{className:"mt-1.5 flex items-center gap-2",children:[m.jsx("div",{className:"h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800",children:m.jsx("div",{className:`h-full ${b.low_stock?"bg-rose-500":"bg-cyan-400"}`,style:{width:`${b.utilization_pct}%`}})}),m.jsxs("span",{className:"font-mono text-[10px] text-slate-300",children:[b.quantity,"/",b.max_capacity]})]})]},b.sku))}):m.jsxs("div",{className:"scrollbar-thin max-h-[430px] space-y-1.5 overflow-y-auto pr-1",children:[r.map(b=>m.jsxs("div",{className:"rounded border border-slate-800/80 bg-[#080d16] px-2.5 py-1.5 text-[10px]",children:[m.jsxs("div",{className:"flex items-center justify-between font-mono",children:[m.jsxs("span",{className:"font-semibold text-cyan-300",children:[b.movement_type," · ",b.sku]}),m.jsxs("span",{className:b.delta<0?"text-rose-400":b.delta>0?"text-emerald-400":"text-slate-400",children:[b.delta>0?`+${b.delta}`:b.delta," (bal ",b.quantity_after,")"]})]}),m.jsx("div",{className:"mt-0.5 text-slate-400",children:b.note}),m.jsxs("div",{className:"mt-0.5 flex justify-between font-mono text-[9px] text-slate-500",children:[m.jsxs("span",{children:[b.robot_id||"operator"," · ",b.barcode_scanned]}),m.jsxs("span",{children:["t=",b.timestamp.toFixed(1),"s"]})]})]},b.movement_id)),r.length===0&&m.jsx("div",{className:"rounded border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500",children:"No stock movements recorded yet. Dispatch tasks to trigger barcode pick/delivery verification."})]})]})}function j_(){const s=Le(u=>u.showToast),[e,t]=Oe.useState(null),[r,o]=Oe.useState("motor_overtemp"),l=Oe.useCallback(async()=>{try{t(await nt.getMaintenance())}catch{}},[]);if(Oe.useEffect(()=>{l();const u=window.setInterval(l,2500);return()=>window.clearInterval(u)},[l]),!e)return m.jsx("div",{className:"p-3 text-xs text-slate-400",children:"Loading health telemetry…"});const d=u=>u==="HEALTHY"?"bg-emerald-500/20 text-emerald-300":u==="MONITOR"?"bg-amber-500/20 text-amber-300":u==="IN_MAINTENANCE"?"bg-blue-500/20 text-blue-300":"bg-rose-500/20 text-rose-300";return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsx("div",{className:"rounded border border-amber-500/30 bg-amber-500/5 px-2.5 py-1.5 text-[10px] text-amber-200/90",children:e.disclaimer}),m.jsxs("div",{className:"grid grid-cols-3 gap-1.5 font-mono text-center",children:[m.jsxs("div",{className:"rounded border border-slate-800 bg-[#080d16] p-2",children:[m.jsx("div",{className:"text-[9px] text-slate-400",children:"AVG HEALTH"}),m.jsxs("div",{className:"text-sm font-bold text-emerald-300",children:[e.summary.avg_health_score,"%"]})]}),m.jsxs("div",{className:"rounded border border-slate-800 bg-[#080d16] p-2",children:[m.jsx("div",{className:"text-[9px] text-slate-400",children:"SERVICE DUE"}),m.jsx("div",{className:"text-sm font-bold text-rose-300",children:e.summary.service_due_count})]}),m.jsxs("div",{className:"rounded border border-slate-800 bg-[#080d16] p-2",children:[m.jsx("div",{className:"text-[9px] text-slate-400",children:"DOWNTIME"}),m.jsxs("div",{className:"text-sm font-bold text-amber-300",children:[e.summary.total_downtime_s,"s"]})]})]}),m.jsxs("div",{className:"flex items-center gap-1.5",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"Simulate Fault:"}),m.jsxs("select",{value:r,onChange:u=>o(u.target.value),className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]",children:[m.jsx("option",{value:"motor_overtemp",children:"motor_overtemp"}),m.jsx("option",{value:"battery_cell_drift",children:"battery_cell_drift"}),m.jsx("option",{value:"lidar_degradation",children:"lidar_degradation"}),m.jsx("option",{value:"wheel_slip",children:"wheel_slip"})]})]}),m.jsx("div",{className:"scrollbar-thin max-h-[300px] space-y-1.5 overflow-y-auto pr-1",children:e.profiles.map(u=>m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsx("span",{className:"font-mono font-bold text-slate-100",children:u.robot_id}),m.jsx("span",{className:`rounded px-1.5 py-0.5 font-mono text-[9px] ${d(u.maintenance_status)}`,children:u.maintenance_status})]}),m.jsxs("div",{className:"mt-1.5 grid grid-cols-2 gap-x-2 gap-y-0.5 font-mono text-[10px] text-slate-400",children:[m.jsxs("span",{children:["Health: ",m.jsxs("strong",{className:"text-cyan-300",children:[u.health_score,"%"]})]}),m.jsxs("span",{children:["SoH: ",m.jsxs("strong",{className:"text-emerald-300",children:[u.battery_soh.toFixed(1),"%"]})]}),m.jsxs("span",{children:["Motor: ",m.jsxs("strong",{className:"text-slate-200",children:[u.motor_health.toFixed(1),"%"]})]}),m.jsxs("span",{children:["Temp: ",m.jsxs("strong",{className:u.motor_temp_c>55?"text-rose-400":"text-amber-300",children:[u.motor_temp_c.toFixed(1),"°C"]})]}),m.jsxs("span",{children:["Wear: ",m.jsxs("strong",{className:"text-slate-200",children:[u.wheel_wear_pct.toFixed(1),"%"]})]}),m.jsxs("span",{children:["RUL (est): ",m.jsxs("strong",{className:"text-blue-300",children:[u.predicted_rul_hours,"h"]})]})]}),u.active_faults.length>0&&m.jsxs("div",{className:"mt-1 flex items-center gap-1 text-[10px] text-rose-300",children:[m.jsx(vg,{className:"h-3 w-3"})," ",u.active_faults.join(", ")]}),m.jsxs("div",{className:"mt-2 flex gap-1.5",children:[m.jsx("button",{type:"button",onClick:()=>nt.simulateFault(u.robot_id,r).then(()=>{s(`Injected ${r} on ${u.robot_id}`),l()}),className:"flex-1 rounded border border-rose-500/35 bg-rose-500/15 py-1 text-[10px] text-rose-200 hover:bg-rose-500/25",children:"Fault"}),u.in_maintenance?m.jsxs("button",{type:"button",onClick:()=>nt.completeMaintenance(u.robot_id).then(()=>{s(`${u.robot_id} restored`),l()}),className:"flex flex-1 items-center justify-center gap-1 rounded bg-emerald-500/25 py-1 text-[10px] text-emerald-200",children:[m.jsx(gc,{className:"h-3 w-3"})," Complete"]}):m.jsxs("button",{type:"button",onClick:()=>nt.startMaintenance(u.robot_id).then(()=>{s(`${u.robot_id} in maintenance`),l()}),className:"flex flex-1 items-center justify-center gap-1 rounded bg-blue-500/20 py-1 text-[10px] text-blue-200",children:[m.jsx(_g,{className:"h-3 w-3"})," Service"]})]})]},u.robot_id))}),e.history.length>0&&m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-2.5",children:[m.jsx("div",{className:"mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400",children:"Maintenance History"}),m.jsx("div",{className:"scrollbar-thin max-h-28 space-y-1 overflow-y-auto text-[10px]",children:e.history.slice(0,8).map(u=>m.jsxs("div",{className:"font-mono text-slate-300",children:[m.jsx("span",{className:"text-cyan-400",children:u.robot_id})," · ",u.detail]},u.event_id))})]})]})}function V_(){const s=Le(l=>l.showToast),[e,t]=Oe.useState(null),r=Oe.useCallback(async()=>{try{t(await nt.getOptimization())}catch{}},[]);if(Oe.useEffect(()=>{r()},[r]),!e)return m.jsx("div",{className:"p-3 text-xs text-slate-400",children:"Calculating warehouse optimization…"});const o=async()=>{const l=await nt.applyPriorityOpt();s(`Optimized ${l.optimized_pending} pending task(s) with ${l.algorithm}`),r()};return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"rounded-lg border border-cyan-500/35 bg-cyan-950/20 p-3",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsxs("div",{children:[m.jsx("div",{className:"text-[10px] uppercase tracking-wider text-cyan-300",children:"Warehouse Efficiency Score"}),m.jsxs("div",{className:"font-mono text-2xl font-bold text-cyan-100",children:[e.efficiency_score,"%"]})]}),m.jsx("button",{type:"button",onClick:r,className:"rounded border border-slate-700 p-1.5 text-slate-300 hover:border-cyan-400",title:"Recalculate",children:m.jsx(Gh,{className:"h-3.5 w-3.5"})})]}),m.jsxs("div",{className:"mt-2 grid grid-cols-2 gap-1 font-mono text-[10px] text-slate-300",children:[m.jsxs("span",{children:["Route Eff: ",e.breakdown.route_efficiency_pct,"%"]}),m.jsxs("span",{children:["Traffic Flow: ",e.breakdown.traffic_flow_score,"%"]}),m.jsxs("span",{children:["Fleet Health: ",e.breakdown.fleet_health_score,"%"]}),m.jsxs("span",{children:["Fulfillment: ",e.breakdown.fulfillment_rate_pct,"%"]})]})]}),m.jsxs("button",{type:"button",onClick:o,className:"flex w-full items-center justify-center gap-1.5 rounded bg-cyan-500/25 py-2 font-semibold text-cyan-100 hover:bg-cyan-500/35",children:[m.jsx(Xh,{className:"h-3.5 w-3.5"})," Apply Priority & Congestion Optimization"]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-300",children:[m.jsx(N_,{className:"h-3.5 w-3.5"})," Optimal Shelf Placement"]}),m.jsxs("div",{className:"space-y-1.5",children:[e.shelf_placement_recommendations.map(l=>m.jsxs("div",{className:"rounded border border-slate-800 bg-slate-900/50 p-2 text-[10px]",children:[m.jsxs("div",{className:"flex justify-between font-mono font-semibold text-cyan-300",children:[m.jsx("span",{children:l.sku}),m.jsxs("span",{className:"text-emerald-300",children:["Save ",l.distance_saving_per_trip_m,"m/trip"]})]}),m.jsxs("div",{className:"mt-0.5 text-slate-300",children:["Move ",m.jsx("strong",{children:l.current_node})," → ",m.jsx("strong",{children:l.recommended_node})," (",l.demand_score," picks)"]})]},l.sku)),e.shelf_placement_recommendations.length===0&&m.jsx("div",{className:"text-[11px] text-slate-500",children:"Current SKU placement is already near-optimal for observed demand."})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-1.5 flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-blue-300",children:[m.jsx("span",{children:"Order Batching Candidates"}),m.jsxs("span",{className:"font-mono text-[10px] text-emerald-300",children:["~",e.estimated_batch_distance_saving_m,"m saved"]})]}),m.jsxs("div",{className:"space-y-1.5",children:[e.order_batches.map(l=>m.jsxs("div",{className:"rounded border border-blue-500/30 bg-blue-950/15 p-2 font-mono text-[10px]",children:[m.jsxs("div",{className:"flex justify-between text-blue-200",children:[m.jsxs("span",{children:[l.batch_id," (",l.size," orders)"]}),m.jsxs("span",{children:["-",l.estimated_saving_m,"m"]})]}),m.jsx("div",{className:"text-slate-400",children:l.order_ids.join(", ")})]},l.batch_id)),e.order_batches.length===0&&m.jsx("div",{className:"text-[11px] text-slate-500",children:"No pending orders share pickup nodes right now."})]})]}),m.jsx("div",{className:"text-[9px] text-slate-500",children:e.data_source})]})}function G_(){const s=Le(w=>w.state),e=Le(w=>w.showToast),[t,r]=Oe.useState([]),[o,l]=Oe.useState("Acme Robotics"),[d,u]=Oe.useState("HIGH"),[h,g]=Oe.useState("drop_1"),[v,_]=Oe.useState([{sku:"SKU-102",quantity:2},{sku:"SKU-104",quantity:1}]),y=Oe.useCallback(async()=>{try{const w=await nt.getOmsOrders();r(w.orders)}catch{}},[]);Oe.useEffect(()=>{y();const w=window.setInterval(y,2e3);return()=>window.clearInterval(w)},[y]);const M=async w=>{w.preventDefault();try{await nt.createOmsOrder({customer_name:o,priority:d,dropoff_node:h,items:v.filter(S=>S.sku.trim())}),e(`Created multi-item order for ${o}`),y()}catch(S){e(`Error: ${S instanceof Error?S.message:String(S)}`)}},E=(s==null?void 0:s.facility.nodes.map(w=>w.id).filter(w=>w.startsWith("drop")))??["drop_1","drop_2"];return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("form",{onSubmit:M,className:"space-y-2 rounded-lg border border-slate-800 bg-[#080d16] p-3",children:[m.jsx("div",{className:"text-[11px] font-semibold uppercase tracking-wider text-cyan-300",children:"New Customer Order (Multi-Item)"}),m.jsx("input",{value:o,onChange:w=>l(w.target.value),placeholder:"Customer name",className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"}),m.jsxs("div",{className:"grid grid-cols-2 gap-1.5",children:[m.jsxs("select",{value:d,onChange:w=>u(w.target.value),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:[m.jsx("option",{value:"LOW",children:"LOW"}),m.jsx("option",{value:"NORMAL",children:"NORMAL"}),m.jsx("option",{value:"HIGH",children:"HIGH"}),m.jsx("option",{value:"URGENT",children:"URGENT"})]}),m.jsx("select",{value:h,onChange:w=>g(w.target.value),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:E.map(w=>m.jsx("option",{value:w,children:w},w))})]}),m.jsxs("div",{className:"space-y-1",children:[v.map((w,S)=>m.jsxs("div",{className:"flex gap-1",children:[m.jsx("input",{value:w.sku,onChange:p=>_(N=>N.map((C,T)=>T===S?{...C,sku:p.target.value}:C)),className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[10px]"}),m.jsx("input",{type:"number",min:1,max:20,value:w.quantity,onChange:p=>_(N=>N.map((C,T)=>T===S?{...C,quantity:Number(p.target.value)}:C)),className:"w-14 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[10px]"})]},S)),m.jsxs("button",{type:"button",onClick:()=>_(w=>[...w,{sku:"SKU-101",quantity:1}]),className:"flex items-center gap-1 text-[10px] text-cyan-300 hover:underline",children:[m.jsx(Ec,{className:"h-3 w-3"})," Add line item"]})]}),m.jsx("button",{type:"submit",className:"w-full rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-100 hover:bg-cyan-500/35",children:"Create & Dispatch Order"})]}),m.jsxs("div",{className:"scrollbar-thin max-h-[340px] space-y-2 overflow-y-auto pr-1",children:[t.map(w=>m.jsxs("div",{className:"rounded-lg border border-slate-800 bg-[#080d16] p-2.5",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsxs("div",{children:[m.jsx("span",{className:"font-mono font-bold text-cyan-200",children:w.customer_order_id}),m.jsx("span",{className:"ml-1.5 text-slate-300",children:w.customer_name})]}),m.jsx("span",{className:"rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[9px] text-emerald-300",children:w.status})]}),m.jsx("div",{className:"mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-800",children:m.jsx("div",{className:"h-full bg-cyan-400 transition-all",style:{width:`${w.progress_pct}%`}})}),m.jsx("div",{className:"mt-1.5 space-y-0.5 font-mono text-[10px] text-slate-400",children:w.items.map((S,p)=>m.jsxs("div",{className:"flex justify-between",children:[m.jsxs("span",{children:[S.quantity,"× ",S.sku," (",S.pickup_node,"→",S.dropoff_node,")"]}),m.jsx("span",{className:S.status==="COMPLETED"?"text-emerald-400":"text-amber-300",children:S.status})]},p))}),m.jsxs("div",{className:"mt-2 flex gap-1.5",children:[w.status!=="FULFILLED"&&w.status!=="CANCELLED"&&m.jsxs("button",{type:"button",onClick:()=>nt.cancelOmsOrder(w.customer_order_id).then(y),className:"flex flex-1 items-center justify-center gap-1 rounded bg-rose-500/15 py-1 text-[10px] text-rose-300",children:[m.jsx(h_,{className:"h-3 w-3"})," Cancel"]}),(w.status==="FAILED"||w.status==="PARTIAL"||w.status==="CANCELLED")&&m.jsxs("button",{type:"button",onClick:()=>nt.retryOmsOrder(w.customer_order_id).then(()=>{e(`Retried ${w.customer_order_id}`),y()}),className:"flex flex-1 items-center justify-center gap-1 rounded bg-amber-500/20 py-1 text-[10px] text-amber-200",children:[m.jsx(Wh,{className:"h-3 w-3"})," Recover"]}),w.status==="FULFILLED"&&m.jsxs("div",{className:"flex items-center gap-1 text-[10px] text-emerald-300",children:[m.jsx(pg,{className:"h-3 w-3"})," Fulfilled (",w.completed_items,"/",w.item_count,")"]})]})]},w.customer_order_id)),t.length===0&&m.jsx("div",{className:"rounded border border-dashed border-slate-800 p-4 text-center text-[11px] text-slate-500",children:"No customer orders yet. Create a multi-item order above."})]})]})}function W_(){const s=Le(l=>l.state),e=Le(l=>l.showToast);if(!s)return m.jsx("div",{className:"p-4 text-xs text-slate-400",children:"Loading simulation telemetry…"});const t=s.overview,r=s.analytics,o=[{label:"Total Robots",value:t.total_robots,icon:jh,color:"text-cyan-300"},{label:"Active",value:t.active_robots,icon:qd,color:"text-blue-300"},{label:"Idle",value:t.idle_robots,icon:Hm,color:"text-slate-300"},{label:"Charging",value:t.charging_robots,icon:o_,color:"text-amber-300"},{label:"Pending Tasks",value:t.pending_tasks,icon:Hm,color:"text-yellow-300"},{label:"Completed",value:t.completed_tasks,icon:gc,color:"text-emerald-300"},{label:"Packages Moved",value:t.total_packages_transported,icon:pg,color:"text-cyan-200"},{label:"Efficiency",value:`${t.warehouse_efficiency_pct}%`,icon:qd,color:"text-emerald-300"}];return m.jsxs("div",{className:"space-y-4",children:[m.jsx("div",{className:"grid grid-cols-2 gap-2",children:o.map(l=>{const d=l.icon;return m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:[m.jsxs("div",{className:"flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-400",children:[m.jsx("span",{children:l.label}),m.jsx(d,{className:`h-3.5 w-3.5 ${l.color}`})]}),m.jsx("div",{className:`mt-1 font-mono text-lg font-bold ${l.color}`,children:l.value})]},l.label)})}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center justify-between",children:[m.jsx("span",{className:"text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:"Auto-Dispatch & Planner"}),m.jsx("span",{className:"rounded bg-cyan-500/15 px-1.5 py-0.5 font-mono text-[10px] text-cyan-300",children:s.algorithm})]}),m.jsxs("div",{className:"flex items-center justify-between gap-2 text-xs",children:[m.jsxs("label",{className:"flex cursor-pointer items-center gap-2 text-slate-300",children:[m.jsx("input",{type:"checkbox",checked:s.auto_assign,onChange:l=>{nt.setAutoAssign(l.target.checked).then(()=>e(`Auto-assign ${l.target.checked?"enabled":"disabled"}`))},className:"accent-cyan-400"}),m.jsx("span",{children:"Automatic task assignment"})]}),m.jsx("button",{type:"button",onClick:()=>nt.generateTasks(6).then(()=>e("Generated 6 SKU delivery tasks")),className:"rounded border border-cyan-500/35 bg-cyan-500/15 px-2 py-1 text-[11px] font-medium text-cyan-200 hover:bg-cyan-500/25",children:"+ Generate Tasks"})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3 text-xs",children:[m.jsx("div",{className:"mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:"Energy & Safety Snapshot"}),m.jsxs("div",{className:"space-y-1.5 font-mono text-[11px]",children:[m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Energy Consumed"}),m.jsxs("span",{className:"text-amber-300",children:[r.total_energy_wh.toFixed(1)," Wh"]})]}),m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Total Distance"}),m.jsxs("span",{className:"text-cyan-300",children:[r.total_distance_m.toFixed(1)," m"]})]}),m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Near-Miss / Collision Alerts"}),m.jsx("span",{className:r.collision_events_count>0?"text-rose-400":"text-emerald-400",children:r.collision_events_count})]}),m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Deadlocks Detected"}),m.jsx("span",{className:r.deadlock_events_count>0?"text-amber-300":"text-emerald-400",children:r.deadlock_events_count})]}),m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Charging Queue"}),m.jsx("span",{className:"text-slate-200",children:r.charging_queue_size})]}),m.jsxs("div",{className:"flex justify-between",children:[m.jsx("span",{className:"text-slate-400",children:"Low-Stock SKUs"}),m.jsx("span",{className:s.inventory_summary.low_stock_count>0?"text-rose-400":"text-emerald-400",children:s.inventory_summary.low_stock_count})]})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsx("div",{className:"mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:"Live Event Stream"}),m.jsx("div",{className:"scrollbar-thin max-h-56 space-y-1.5 overflow-y-auto pr-1 text-[11px]",children:s.events.activity.map((l,d)=>m.jsxs("div",{className:"rounded border border-slate-800/70 bg-slate-900/50 px-2 py-1",children:[m.jsxs("div",{className:"flex items-center justify-between font-mono text-[9px] text-slate-500",children:[m.jsx("span",{className:"uppercase text-cyan-400/90",children:l.kind}),m.jsxs("span",{children:["t=",l.t.toFixed(1),"s"]})]}),m.jsx("div",{className:"mt-0.5 text-slate-300",children:l.message})]},d))})]}),m.jsx("div",{className:"rounded border border-amber-500/25 bg-amber-500/5 px-2.5 py-2 text-[10px] leading-relaxed text-amber-200/80",children:s.disclaimer})]})}const X_=[{id:"astar",label:"A* Search",desc:"Euclidean/max-speed heuristic shortest-time route."},{id:"dijkstra",label:"Dijkstra",desc:"Exhaustive minimum-time baseline graph search."},{id:"congestion_astar",label:"Congestion-Aware A*",desc:"Penalizes busy lanes, reservations & bottlenecks."}];function Y_(){const s=Le(E=>E.state),e=Le(E=>E.compareResult),t=Le(E=>E.setCompareResult),r=Le(E=>E.showToast),o=(s==null?void 0:s.facility.nodes.map(E=>E.id))??[],l=(s==null?void 0:s.facility.edges.map(E=>E.id))??[],[d,u]=Oe.useState(o.includes("pick_1")?"pick_1":o[0]??"pick_1"),[h,g]=Oe.useState(o.includes("drop_4")?"drop_4":o[o.length-1]??"drop_1"),[v,_]=Oe.useState("");if(!s)return null;const y=async()=>{try{const E=await nt.compareRoutes(d,h);t(E),r("Algorithm comparison completed")}catch(E){r(`Error: ${E instanceof Error?E.message:String(E)}`)}},M=async()=>{try{await nt.addObstacle({label:v?`Blocked Lane ${v}`:"Dynamic Pallet Spill",edge_ids:v?[v]:void 0}),r("Dynamic obstacle injected")}catch(E){r(`Error: ${E instanceof Error?E.message:String(E)}`)}};return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsx("div",{className:"mb-2 text-[11px] font-semibold uppercase tracking-wider text-cyan-300",children:"Active Planner"}),m.jsx("div",{className:"space-y-1.5",children:X_.map(E=>m.jsxs("button",{type:"button",onClick:()=>nt.setAlgorithm(E.id).then(()=>r(`Planner set to ${E.label}`)),className:`w-full rounded-md border p-2 text-left transition ${s.algorithm===E.id?"border-cyan-400/70 bg-cyan-500/15 text-cyan-100":"border-slate-800 bg-slate-900/50 text-slate-300 hover:border-slate-700"}`,children:[m.jsx("div",{className:"font-semibold",children:E.label}),m.jsx("div",{className:"text-[10px] text-slate-400",children:E.desc})]},E.id))}),m.jsx("div",{className:"mt-2 text-[9px] text-amber-300/80",children:"Deterministic graph-search algorithms — not ML/AI-trained models."})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:[m.jsx(v_,{className:"h-3.5 w-3.5 text-cyan-400"})," Compare Algorithms"]}),m.jsxs("div",{className:"grid grid-cols-2 gap-2",children:[m.jsx("select",{value:d,onChange:E=>u(E.target.value),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:o.map(E=>m.jsx("option",{value:E,children:E},E))}),m.jsx("select",{value:h,onChange:E=>g(E.target.value),className:"rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:o.map(E=>m.jsx("option",{value:E,children:E},E))})]}),m.jsx("button",{type:"button",onClick:y,className:"mt-2 w-full rounded bg-cyan-500/25 py-1.5 font-semibold text-cyan-200 hover:bg-cyan-500/35",children:"Run Benchmark"}),e&&m.jsxs("div",{className:"mt-2.5 space-y-1.5",children:[["dijkstra","astar","congestion_astar"].map(E=>{const w=e.results[E];return m.jsxs("div",{className:"rounded border border-slate-800 bg-slate-900/60 p-2 font-mono text-[10px]",children:[m.jsxs("div",{className:"flex justify-between font-semibold text-cyan-200",children:[m.jsx("span",{children:E}),m.jsx("span",{children:w.found?`${w.distance_m}m · ${w.estimated_time_s}s`:"BLOCKED"})]}),m.jsxs("div",{className:"mt-0.5 flex justify-between text-slate-400",children:[m.jsxs("span",{children:["Expanded: ",w.nodes_expanded]}),m.jsxs("span",{children:["Eff: ",w.efficiency_pct,"%"]}),m.jsxs("span",{children:[w.compute_time_ms,"ms"]})]})]},E)}),m.jsxs("div",{className:"text-[10px] text-emerald-300",children:["A* node reduction: ",e.summary.astar_node_reduction_pct,"% · Rerouted:"," ",e.summary.congestion_rerouted?"Yes":"No"]})]})]}),m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-orange-300",children:[m.jsx(Vh,{className:"h-3.5 w-3.5"})," Dynamic Obstacles"]}),m.jsxs("div",{className:"flex gap-1.5",children:[m.jsxs("select",{value:v,onChange:E=>_(E.target.value),className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px]",children:[m.jsx("option",{value:"",children:"Default central lane"}),l.map(E=>m.jsx("option",{value:E,children:E},E))]}),m.jsx("button",{type:"button",onClick:M,className:"rounded border border-orange-500/40 bg-orange-500/20 px-2.5 py-1 font-semibold text-orange-200 hover:bg-orange-500/30",children:"Inject"})]}),m.jsxs("div",{className:"mt-2 space-y-1",children:[s.obstacles.map(E=>m.jsxs("div",{className:"flex items-center justify-between rounded border border-orange-500/30 bg-orange-950/20 px-2 py-1 text-[10px]",children:[m.jsxs("div",{children:[m.jsx("div",{className:"font-semibold text-orange-200",children:E.label}),m.jsx("div",{className:"font-mono text-[9px] text-slate-400",children:E.edge_ids.join(", ")})]}),m.jsx("button",{type:"button",onClick:()=>nt.deleteObstacle(E.obstacle_id).then(()=>r("Obstacle removed")),className:"text-slate-400 hover:text-rose-400",children:m.jsx(_o,{className:"h-3.5 w-3.5"})})]},E.obstacle_id)),s.obstacles.length===0&&m.jsx("div",{className:"text-[10px] text-slate-500",children:"No active runtime obstacles."})]})]}),s.events.deadlocks.length>0&&m.jsxs("div",{className:"rounded-lg border border-amber-500/30 bg-amber-950/15 p-2.5 text-[10px]",children:[m.jsx("div",{className:"mb-1 font-semibold uppercase tracking-wider text-amber-300",children:"Recent Deadlock Recoveries"}),s.events.deadlocks.slice(0,4).map((E,w)=>m.jsxs("div",{className:"font-mono text-slate-300",children:["t=",E.t,"s · ",E.cycle.join(" → ")," (",E.action,")"]},w))]})]})}function $_(){const s=Le(r=>r.state),e=Le(r=>r.showToast);if(!s)return null;const t=async(r,o)=>{try{await nt.runScenario(r),e(`Scenario launched: ${o}`)}catch(l){e(`Error: ${l instanceof Error?l.message:String(l)}`)}};return m.jsxs("div",{className:"space-y-2.5 text-xs",children:[m.jsx("p",{className:"text-[11px] text-slate-400",children:"Select a predefined scenario to reconfigure the fleet, tasks, routing algorithm, battery levels, and obstacles."}),m.jsx("div",{className:"scrollbar-thin max-h-[500px] space-y-2 overflow-y-auto pr-1",children:s.scenarios.map(r=>{const o=s.active_scenario===r.id;return m.jsxs("div",{className:`rounded-lg border p-3 transition ${o?"border-cyan-400/70 bg-cyan-950/25":"border-slate-800/90 bg-[#080d16] hover:border-slate-700"}`,children:[m.jsxs("div",{className:"flex items-start justify-between gap-2",children:[m.jsxs("div",{children:[m.jsx("div",{className:"font-semibold text-slate-100",children:r.name}),m.jsx("div",{className:"mt-0.5 text-[10px] leading-relaxed text-slate-400",children:r.description})]}),m.jsxs("button",{type:"button",onClick:()=>t(r.id,r.name),className:"flex shrink-0 items-center gap-1 rounded border border-cyan-500/40 bg-cyan-500/20 px-2.5 py-1 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/30",children:[m.jsx(d_,{className:"h-3.5 w-3.5"})," Run"]})]}),m.jsxs("div",{className:"mt-2 flex flex-wrap gap-1.5 font-mono text-[9px]",children:[m.jsxs("span",{className:"rounded bg-slate-800 px-1.5 py-0.5 text-cyan-300",children:[r.robot_count," AMRs"]}),m.jsxs("span",{className:"rounded bg-slate-800 px-1.5 py-0.5 text-blue-300",children:[r.task_count," tasks"]}),m.jsx("span",{className:"rounded bg-slate-800 px-1.5 py-0.5 text-emerald-300",children:r.algorithm}),m.jsxs("span",{className:"rounded bg-slate-800 px-1.5 py-0.5 text-amber-300",children:[r.sim_speed,"x"]})]})]},r.id)})})]})}function q_(){const s=Le(p=>p.replayMode),e=Le(p=>p.setReplay),t=Le(p=>p.showToast),[r,o]=Oe.useState(""),[l,d]=Oe.useState([]),[u,h]=Oe.useState([]),[g,v]=Oe.useState(0),[_,y]=Oe.useState(!1),M=Oe.useCallback(async()=>{try{const[p,N]=await Promise.all([nt.getSnapshots(),nt.getReplayFrames(180)]);d(p.snapshots),h(N.frames),!s&&N.frames.length>0&&v(N.frames.length-1)}catch{}},[s]);Oe.useEffect(()=>{M();const p=window.setInterval(M,2500);return()=>window.clearInterval(p)},[M]),Oe.useEffect(()=>{if(!_||!s||u.length===0)return;const p=window.setInterval(()=>{v(N=>{const C=N+1;return C>=u.length?(y(!1),u.length-1):(e(!0,u[C]),C)})},300);return()=>window.clearInterval(p)},[_,s,u,e]);const E=async p=>{p.preventDefault();const N=await nt.saveSnapshot(r);o(""),t(`Saved snapshot '${N.snapshot.name}'`),M()},w=async p=>{y(!1),e(!1,null),await nt.restoreSnapshot(p),t("Restored warehouse snapshot"),M()},S=p=>{v(p),u[p]&&e(!0,u[p])};return m.jsxs("div",{className:"space-y-3 text-xs",children:[m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"mb-2 flex items-center justify-between",children:[m.jsxs("span",{className:"flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300",children:[m.jsx(fg,{className:"h-3.5 w-3.5"})," Historical Replay"]}),m.jsx("button",{type:"button",onClick:()=>{y(!1),e(!1,null)},className:`rounded px-2 py-0.5 font-mono text-[10px] ${s?"bg-amber-500/20 text-amber-300":"bg-emerald-500/20 text-emerald-300"}`,children:s?"REPLAY → LIVE":"LIVE"})]}),u.length>0?m.jsxs(m.Fragment,{children:[m.jsx("input",{type:"range",min:0,max:Math.max(0,u.length-1),value:Math.min(g,Math.max(0,u.length-1)),onChange:p=>S(Number(p.target.value)),className:"w-full accent-cyan-400"}),m.jsxs("div",{className:"mt-1.5 flex items-center justify-between font-mono text-[10px] text-slate-400",children:[m.jsx("span",{children:u[g]?`t=${u[g].sim_time}s`:"—"}),m.jsx("div",{className:"flex gap-1.5",children:m.jsxs("button",{type:"button",onClick:()=>{!s&&u.length>0&&e(!0,u[0]),s||v(0),y(p=>!p)},className:"flex items-center gap-1 rounded bg-cyan-500/20 px-2 py-0.5 text-cyan-200",children:[_?m.jsx(mg,{className:"h-3 w-3"}):m.jsx(Mc,{className:"h-3 w-3"}),_?"Pause":"Play"]})}),m.jsxs("span",{children:[u.length," frames"]})]})]}):m.jsx("div",{className:"text-[11px] text-slate-500",children:"Recording frames as simulation runs…"})]}),m.jsxs("form",{onSubmit:E,className:"space-y-2 rounded-lg border border-slate-800/90 bg-[#080d16] p-3",children:[m.jsxs("div",{className:"flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-300",children:[m.jsx(ug,{className:"h-3.5 w-3.5 text-cyan-400"})," Save Simulation Snapshot"]}),m.jsxs("div",{className:"flex gap-1.5",children:[m.jsx("input",{value:r,onChange:p=>o(p.target.value),placeholder:"Peak Shift Checkpoint",className:"flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs"}),m.jsx("button",{type:"submit",className:"rounded bg-cyan-500/25 px-3 py-1 font-semibold text-cyan-200 hover:bg-cyan-500/35",children:"Save"})]})]}),m.jsxs("div",{className:"scrollbar-thin max-h-[340px] space-y-1.5 overflow-y-auto pr-1",children:[l.map(p=>m.jsx("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2.5",children:m.jsxs("div",{className:"flex items-center justify-between gap-2",children:[m.jsxs("div",{children:[m.jsx("div",{className:"font-semibold text-slate-100",children:p.name}),m.jsxs("div",{className:"font-mono text-[10px] text-slate-400",children:["t=",p.sim_time,"s · ",p.robot_count," AMRs · ",p.order_count," orders · ",p.algorithm]})]}),m.jsxs("div",{className:"flex gap-1",children:[m.jsxs("button",{type:"button",onClick:()=>w(p.snapshot_id),className:"flex items-center gap-1 rounded border border-emerald-500/40 bg-emerald-500/15 px-2 py-1 text-[10px] text-emerald-300 hover:bg-emerald-500/25",children:[m.jsx(Wh,{className:"h-3 w-3"})," Restore"]}),m.jsx("button",{type:"button",onClick:()=>nt.deleteSnapshot(p.snapshot_id).then(M),className:"rounded p-1 text-slate-500 hover:text-rose-400",children:m.jsx(_o,{className:"h-3.5 w-3.5"})})]})]})},p.snapshot_id)),l.length===0&&m.jsx("div",{className:"rounded border border-dashed border-slate-800 p-4 text-center text-[11px] text-slate-500",children:"No snapshots saved yet. Capture a checkpoint to test restoration."})]})]})}function K_(){const s=Le(p=>p.state),e=Le(p=>p.showToast),t=(s==null?void 0:s.facility.nodes.map(p=>p.id))??[],r=t.includes("pick_1")?"pick_1":t[0]??"",o=t.includes("drop_1")?"drop_1":t[t.length-1]??"",[l,d]=Oe.useState(r),[u,h]=Oe.useState(o),[g,v]=Oe.useState(1),[_,y]=Oe.useState(""),[M,E]=Oe.useState("");if(!s)return null;const w=async p=>{p.preventDefault();try{await nt.createTask({pickup_node:l||r,dropoff_node:u||o,priority:g,robot_id:_||void 0,sku:M||void 0}),e("Task created and queued"),E("")}catch(N){e(`Error: ${N instanceof Error?N.message:String(N)}`)}},S=p=>p==="COMPLETED"?"bg-emerald-500/20 text-emerald-300 border-emerald-500/40":p==="IN_PROGRESS"?"bg-cyan-500/20 text-cyan-300 border-cyan-500/40":p==="PENDING"?"bg-amber-500/20 text-amber-300 border-amber-500/40":"bg-slate-700/40 text-slate-300 border-slate-600/40";return m.jsxs("div",{className:"space-y-3",children:[m.jsxs("form",{onSubmit:w,className:"space-y-2 rounded-lg border border-slate-800/90 bg-[#080d16] p-3 text-xs",children:[m.jsxs("div",{className:"flex items-center justify-between",children:[m.jsx("span",{className:"text-[11px] font-semibold uppercase tracking-wider text-cyan-300",children:"Create Task"}),m.jsxs("label",{className:"flex items-center gap-1.5 text-[10px] text-slate-400",children:[m.jsx("input",{type:"checkbox",checked:s.auto_assign,onChange:p=>nt.setAutoAssign(p.target.checked),className:"accent-cyan-400"}),"Auto-assign"]})]}),m.jsxs("div",{className:"grid grid-cols-2 gap-2",children:[m.jsxs("label",{className:"space-y-1",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"Pickup"}),m.jsx("select",{value:l||r,onChange:p=>d(p.target.value),className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100",children:t.map(p=>m.jsx("option",{value:p,children:p},p))})]}),m.jsxs("label",{className:"space-y-1",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"Delivery"}),m.jsx("select",{value:u||o,onChange:p=>h(p.target.value),className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100",children:t.map(p=>m.jsx("option",{value:p,children:p},p))})]})]}),m.jsxs("div",{className:"grid grid-cols-3 gap-2",children:[m.jsxs("label",{className:"space-y-1",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"Priority"}),m.jsxs("select",{value:g,onChange:p=>v(Number(p.target.value)),className:"w-full rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[11px]",children:[m.jsx("option",{value:0,children:"P0 Low"}),m.jsx("option",{value:1,children:"P1 Normal"}),m.jsx("option",{value:2,children:"P2 High"}),m.jsx("option",{value:3,children:"P3 Urgent"})]})]}),m.jsxs("label",{className:"space-y-1",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"Assign Robot"}),m.jsxs("select",{value:_,onChange:p=>y(p.target.value),className:"w-full rounded border border-slate-700 bg-slate-900 px-1.5 py-1 font-mono text-[11px]",children:[m.jsx("option",{value:"",children:"Auto"}),s.robots.map(p=>m.jsx("option",{value:p.robot_id,children:p.robot_id},p.robot_id))]})]}),m.jsxs("label",{className:"space-y-1",children:[m.jsx("span",{className:"text-[10px] text-slate-400",children:"SKU (opt)"}),m.jsx("input",{value:M,onChange:p=>E(p.target.value),placeholder:"SKU-102",className:"w-full rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-[11px] text-slate-100 placeholder:text-slate-600"})]})]}),m.jsxs("div",{className:"flex gap-1.5 pt-1",children:[m.jsxs("button",{type:"submit",className:"flex flex-1 items-center justify-center gap-1 rounded bg-cyan-500/25 py-1.5 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/35",children:[m.jsx(Mc,{className:"h-3 w-3"})," Dispatch Task"]}),m.jsxs("button",{type:"button",onClick:()=>nt.generateTasks(6).then(()=>e("Generated 6 tasks")),className:"flex items-center gap-1 rounded border border-blue-500/40 bg-blue-500/15 px-2 py-1.5 text-[11px] text-blue-300 hover:bg-blue-500/25",children:[m.jsx(qd,{className:"h-3 w-3"})," +6"]}),m.jsx("button",{type:"button",onClick:()=>nt.clearTasks().then(()=>e("Cleared pending tasks")),className:"rounded border border-slate-700 px-2 py-1.5 text-slate-400 hover:border-rose-500/40 hover:text-rose-300",title:"Clear pending",children:m.jsx(_o,{className:"h-3.5 w-3.5"})})]})]}),m.jsxs("div",{className:"scrollbar-thin max-h-[380px] space-y-1.5 overflow-y-auto pr-1",children:[s.orders.length===0&&m.jsx("div",{className:"rounded border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500",children:"No tasks yet — create one or click +6 to generate workload."}),s.orders.map(p=>{var N,C;return m.jsxs("div",{className:"rounded-lg border border-slate-800/90 bg-[#080d16] p-2 text-[11px]",children:[m.jsxs("div",{className:"flex items-center justify-between gap-2",children:[m.jsxs("div",{className:"flex items-center gap-1.5",children:[m.jsx("span",{className:"font-mono font-semibold text-slate-100",children:p.order_id}),m.jsxs("span",{className:"rounded bg-slate-800 px-1 py-0.5 font-mono text-[9px] text-amber-300",children:["P",p.priority]}),p.sku&&m.jsx("span",{className:"font-mono text-[9px] text-cyan-400",children:p.sku})]}),m.jsx("span",{className:`rounded border px-1.5 py-0.5 font-mono text-[9px] ${S(p.state)}`,children:p.state})]}),m.jsxs("div",{className:"mt-1 flex items-center justify-between font-mono text-[10px] text-slate-400",children:[m.jsxs("span",{children:[p.pickup_node," → ",p.dropoff_node]}),m.jsx("span",{className:"text-slate-200",children:p.robot_id??"unassigned"})]}),m.jsxs("div",{className:"mt-1 flex items-center justify-between text-[9px] text-slate-500",children:[m.jsxs("div",{className:"flex gap-2",children:[((N=p.verification)==null?void 0:N.pickup_verified)&&m.jsxs("span",{className:"flex items-center gap-0.5 text-purple-300",children:[m.jsx(gc,{className:"h-2.5 w-2.5"})," Pick Verified"]}),((C=p.verification)==null?void 0:C.delivery_verified)&&m.jsxs("span",{className:"flex items-center gap-0.5 text-emerald-300",children:[m.jsx(gc,{className:"h-2.5 w-2.5"})," Delivery Verified"]})]}),p.duration!==null&&m.jsxs("span",{className:"font-mono text-emerald-400",children:[p.duration.toFixed(1),"s"]})]})]},p.order_id)})]})]})}const Z_=[1,2,5,10];function J_(){const s=Le(N=>N.state),e=Le(N=>N.connected),t=Le(N=>N.cameraMode),r=Le(N=>N.showRoutes),o=Le(N=>N.showLabels),l=Le(N=>N.showCollisions),d=Le(N=>N.showHeatmap),u=Le(N=>N.setCameraMode),h=Le(N=>N.toggleRoutes),g=Le(N=>N.toggleLabels),v=Le(N=>N.toggleCollisions),_=Le(N=>N.toggleHeatmap),y=Le(N=>N.triggerResetCamera),M=Le(N=>N.showToast),E=(s==null?void 0:s.sim.running)??!1,w=(s==null?void 0:s.sim.speed)??1,S=(s==null?void 0:s.global_estop)??!1,p=async(N,C)=>{try{await N(),M(C)}catch(T){M(`Error: ${T instanceof Error?T.message:String(T)}`)}};return m.jsxs("header",{className:"glass-panel z-20 flex h-14 shrink-0 items-center justify-between gap-2 border-b border-cyan-500/20 px-3",children:[m.jsxs("div",{className:"flex items-center gap-2.5",children:[m.jsx("div",{className:"flex h-8 w-8 items-center justify-center rounded-lg border border-cyan-400/40 bg-cyan-500/15 font-mono text-sm font-bold text-cyan-300 shadow-[0_0_16px_rgba(0,216,255,0.2)]",children:"WR"}),m.jsxs("div",{className:"leading-tight",children:[m.jsxs("div",{className:"flex items-center gap-1.5 text-sm font-bold tracking-wide text-slate-100",children:["WAREHOUSE ",m.jsx("span",{className:"text-cyan-400",children:"AI 2.0"})]}),m.jsxs("div",{className:"flex items-center gap-1.5 font-mono text-[10px] text-slate-400",children:[m.jsx("span",{className:`inline-block h-1.5 w-1.5 rounded-full ${e?"bg-emerald-400 shadow-[0_0_6px_#34d399]":"bg-rose-500"}`}),m.jsx("span",{children:s?`${s.facility.name} · t=${s.sim.sim_time.toFixed(1)}s`:"CONNECTING…"})]})]})]}),m.jsxs("div",{className:"flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-[#070b12]/80 px-2 py-1",children:[m.jsxs("button",{type:"button",onClick:()=>p(()=>nt.simControl({action:E?"pause":"resume"}),E?"Simulation paused":"Simulation resumed"),className:`flex items-center gap-1 rounded px-2 py-1 text-xs font-medium transition ${E?"bg-amber-500/15 text-amber-300 hover:bg-amber-500/25":"bg-cyan-500/20 text-cyan-200 hover:bg-cyan-500/30"}`,title:E?"Pause simulation":"Start / Resume simulation",children:[E?m.jsx(mg,{className:"h-3.5 w-3.5"}):m.jsx(Mc,{className:"h-3.5 w-3.5"}),m.jsx("span",{className:"hidden xl:inline",children:E?"Pause":"Start"})]}),m.jsx("button",{type:"button",onClick:()=>p(()=>nt.resetSim((s==null?void 0:s.overview.total_robots)??6),"Simulation reset"),className:"rounded p-1 text-slate-300 hover:bg-slate-800 hover:text-cyan-300",title:"Reset simulation",children:m.jsx(Wh,{className:"h-3.5 w-3.5"})}),m.jsx("div",{className:"mx-1 h-4 w-px bg-slate-700/70"}),Z_.map(N=>m.jsxs("button",{type:"button",onClick:()=>p(()=>nt.simControl({action:"set_speed",speed:N}),`Speed set to ${N}x`),className:`rounded px-1.5 py-0.5 font-mono text-[11px] transition ${Math.abs(w-N)<.1?"bg-cyan-500/25 text-cyan-200 ring-1 ring-cyan-400/50":"text-slate-400 hover:bg-slate-800 hover:text-slate-200"}`,children:[N,"x"]},N)),m.jsx("div",{className:"mx-1 h-4 w-px bg-slate-700/70"}),m.jsxs("button",{type:"button",onClick:()=>p(()=>nt.addRobot(),"Added new AMR"),className:"flex items-center gap-1 rounded px-1.5 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/15",title:"Add robot to fleet",children:[m.jsx(Ec,{className:"h-3.5 w-3.5"}),m.jsx(jh,{className:"h-3.5 w-3.5"})]}),m.jsxs("button",{type:"button",onClick:()=>p(()=>nt.generateTasks(5),"Generated 5 tasks"),className:"hidden items-center gap-1 rounded px-1.5 py-1 text-[11px] text-blue-300 hover:bg-blue-500/15 lg:flex",title:"Generate 5 random SKU delivery tasks",children:[m.jsx(s_,{className:"h-3.5 w-3.5"}),m.jsx("span",{children:"+5 Tasks"})]}),m.jsx("button",{type:"button",onClick:()=>p(()=>nt.clearTasks(),"Cleared pending tasks"),className:"hidden rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-rose-300 xl:block",title:"Clear pending tasks",children:m.jsx(_o,{className:"h-3.5 w-3.5"})})]}),m.jsxs("div",{className:"hidden items-center gap-1 md:flex",children:[m.jsx("button",{type:"button",onClick:h,title:"Toggle planned routes",className:`rounded p-1.5 text-xs ${r?"bg-cyan-500/20 text-cyan-300":"text-slate-500 hover:bg-slate-800"}`,children:m.jsx(gg,{className:"h-3.5 w-3.5"})}),m.jsx("button",{type:"button",onClick:g,title:"Toggle robot labels",className:`rounded p-1.5 text-xs ${o?"bg-cyan-500/20 text-cyan-300":"text-slate-500 hover:bg-slate-800"}`,children:m.jsx(R_,{className:"h-3.5 w-3.5"})}),m.jsx("button",{type:"button",onClick:v,title:"Toggle collision markers",className:`rounded p-1.5 text-xs ${l?"bg-amber-500/20 text-amber-300":"text-slate-500 hover:bg-slate-800"}`,children:m.jsx(xg,{className:"h-3.5 w-3.5"})}),m.jsx("button",{type:"button",onClick:_,title:"Toggle congestion heatmap",className:`rounded p-1.5 text-xs ${d?"bg-rose-500/20 text-rose-300":"text-slate-500 hover:bg-slate-800"}`,children:m.jsx(g_,{className:"h-3.5 w-3.5"})}),m.jsx("div",{className:"mx-1 h-4 w-px bg-slate-700/70"}),["perspective","top","follow"].map(N=>m.jsxs("button",{type:"button",onClick:()=>N==="perspective"?y():u(N),className:`flex items-center gap-1 rounded px-2 py-1 text-[11px] capitalize ${t===N?"bg-blue-500/25 text-blue-200 ring-1 ring-blue-400/40":"text-slate-400 hover:bg-slate-800"}`,children:[N==="perspective"?m.jsx(ug,{className:"h-3 w-3"}):m.jsx(m_,{className:"h-3 w-3"}),m.jsx("span",{className:"hidden lg:inline",children:N})]},N))]}),m.jsxs("div",{className:"flex items-center gap-2",children:[m.jsxs("button",{type:"button",onClick:()=>p(()=>S?nt.releaseEstop():nt.triggerEstop("Operator Header E-Stop"),S?"Emergency stop released":"EMERGENCY STOP ENGAGED"),className:`flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-semibold tracking-wide transition ${S?"animate-pulse border-rose-400 bg-rose-600 text-white shadow-[0_0_16px_rgba(244,63,94,0.6)]":"border-rose-500/40 bg-rose-500/15 text-rose-300 hover:bg-rose-500/25"}`,children:[m.jsx(Vh,{className:"h-3.5 w-3.5"}),m.jsx("span",{children:S?"RELEASE":"E-STOP"})]}),m.jsx("a",{href:"/",className:"hidden rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 xl:inline",children:"2D Graph"}),m.jsx("a",{href:"/wms",className:"hidden rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:border-cyan-500/40 hover:text-cyan-200 xl:inline",children:"WMS"})]})]})}/**
 * @license
 * Copyright 2010-2024 Three.js Authors
 * SPDX-License-Identifier: MIT
 */const Yh="170",lo={ROTATE:0,DOLLY:1,PAN:2},so={ROTATE:0,PAN:1,DOLLY_PAN:2,DOLLY_ROTATE:3},Q_=0,Gm=1,ey=2,Sg=1,Mg=2,Ji=3,kr=0,Gn=1,Zn=2,Ir=0,co=1,Wm=2,Xm=3,Ym=4,ty=5,os=100,ny=101,iy=102,ry=103,sy=104,oy=200,ay=201,ly=202,cy=203,Kd=204,Zd=205,uy=206,dy=207,hy=208,fy=209,py=210,my=211,gy=212,xy=213,vy=214,Jd=0,Qd=1,eh=2,fo=3,th=4,nh=5,ih=6,rh=7,Eg=0,_y=1,yy=2,Ur=0,Sy=1,My=2,Ey=3,wg=4,wy=5,by=6,Ty=7,bg=300,po=301,mo=302,sh=303,oh=304,wc=306,ah=1e3,ls=1001,lh=1002,Ei=1003,Ay=1004,Pl=1005,Di=1006,fd=1007,cs=1008,rr=1009,Tg=1010,Ag=1011,xa=1012,$h=1013,us=1014,er=1015,Ea=1016,qh=1017,Kh=1018,go=1020,Cg=35902,Rg=1021,Ng=1022,Mi=1023,Pg=1024,Lg=1025,uo=1026,xo=1027,Dg=1028,Zh=1029,Ig=1030,Jh=1031,Qh=1033,ac=33776,lc=33777,cc=33778,uc=33779,ch=35840,uh=35841,dh=35842,hh=35843,fh=36196,ph=37492,mh=37496,gh=37808,xh=37809,vh=37810,_h=37811,yh=37812,Sh=37813,Mh=37814,Eh=37815,wh=37816,bh=37817,Th=37818,Ah=37819,Ch=37820,Rh=37821,dc=36492,Nh=36494,Ph=36495,Ug=36283,Lh=36284,Dh=36285,Ih=36286,Cy=3200,Ry=3201,Og=0,Ny=1,Dr="",ai="srgb",yo="srgb-linear",bc="linear",Ut="srgb",Hs=7680,$m=519,Py=512,Ly=513,Dy=514,kg=515,Iy=516,Uy=517,Oy=518,ky=519,Uh=35044,qm="300 es",tr=2e3,xc=2001;class ms{addEventListener(e,t){this._listeners===void 0&&(this._listeners={});const r=this._listeners;r[e]===void 0&&(r[e]=[]),r[e].indexOf(t)===-1&&r[e].push(t)}hasEventListener(e,t){if(this._listeners===void 0)return!1;const r=this._listeners;return r[e]!==void 0&&r[e].indexOf(t)!==-1}removeEventListener(e,t){if(this._listeners===void 0)return;const o=this._listeners[e];if(o!==void 0){const l=o.indexOf(t);l!==-1&&o.splice(l,1)}}dispatchEvent(e){if(this._listeners===void 0)return;const r=this._listeners[e.type];if(r!==void 0){e.target=this;const o=r.slice(0);for(let l=0,d=o.length;l<d;l++)o[l].call(this,e);e.target=null}}}const bn=["00","01","02","03","04","05","06","07","08","09","0a","0b","0c","0d","0e","0f","10","11","12","13","14","15","16","17","18","19","1a","1b","1c","1d","1e","1f","20","21","22","23","24","25","26","27","28","29","2a","2b","2c","2d","2e","2f","30","31","32","33","34","35","36","37","38","39","3a","3b","3c","3d","3e","3f","40","41","42","43","44","45","46","47","48","49","4a","4b","4c","4d","4e","4f","50","51","52","53","54","55","56","57","58","59","5a","5b","5c","5d","5e","5f","60","61","62","63","64","65","66","67","68","69","6a","6b","6c","6d","6e","6f","70","71","72","73","74","75","76","77","78","79","7a","7b","7c","7d","7e","7f","80","81","82","83","84","85","86","87","88","89","8a","8b","8c","8d","8e","8f","90","91","92","93","94","95","96","97","98","99","9a","9b","9c","9d","9e","9f","a0","a1","a2","a3","a4","a5","a6","a7","a8","a9","aa","ab","ac","ad","ae","af","b0","b1","b2","b3","b4","b5","b6","b7","b8","b9","ba","bb","bc","bd","be","bf","c0","c1","c2","c3","c4","c5","c6","c7","c8","c9","ca","cb","cc","cd","ce","cf","d0","d1","d2","d3","d4","d5","d6","d7","d8","d9","da","db","dc","dd","de","df","e0","e1","e2","e3","e4","e5","e6","e7","e8","e9","ea","eb","ec","ed","ee","ef","f0","f1","f2","f3","f4","f5","f6","f7","f8","f9","fa","fb","fc","fd","fe","ff"],hc=Math.PI/180,Oh=180/Math.PI;function nr(){const s=Math.random()*4294967295|0,e=Math.random()*4294967295|0,t=Math.random()*4294967295|0,r=Math.random()*4294967295|0;return(bn[s&255]+bn[s>>8&255]+bn[s>>16&255]+bn[s>>24&255]+"-"+bn[e&255]+bn[e>>8&255]+"-"+bn[e>>16&15|64]+bn[e>>24&255]+"-"+bn[t&63|128]+bn[t>>8&255]+"-"+bn[t>>16&255]+bn[t>>24&255]+bn[r&255]+bn[r>>8&255]+bn[r>>16&255]+bn[r>>24&255]).toLowerCase()}function vn(s,e,t){return Math.max(e,Math.min(t,s))}function Fy(s,e){return(s%e+e)%e}function pd(s,e,t){return(1-t)*s+t*e}function Li(s,e){switch(e.constructor){case Float32Array:return s;case Uint32Array:return s/4294967295;case Uint16Array:return s/65535;case Uint8Array:return s/255;case Int32Array:return Math.max(s/2147483647,-1);case Int16Array:return Math.max(s/32767,-1);case Int8Array:return Math.max(s/127,-1);default:throw new Error("Invalid component type.")}}function Ot(s,e){switch(e.constructor){case Float32Array:return s;case Uint32Array:return Math.round(s*4294967295);case Uint16Array:return Math.round(s*65535);case Uint8Array:return Math.round(s*255);case Int32Array:return Math.round(s*2147483647);case Int16Array:return Math.round(s*32767);case Int8Array:return Math.round(s*127);default:throw new Error("Invalid component type.")}}const zy={DEG2RAD:hc};class Ce{constructor(e=0,t=0){Ce.prototype.isVector2=!0,this.x=e,this.y=t}get width(){return this.x}set width(e){this.x=e}get height(){return this.y}set height(e){this.y=e}set(e,t){return this.x=e,this.y=t,this}setScalar(e){return this.x=e,this.y=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;default:throw new Error("index is out of range: "+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;default:throw new Error("index is out of range: "+e)}}clone(){return new this.constructor(this.x,this.y)}copy(e){return this.x=e.x,this.y=e.y,this}add(e){return this.x+=e.x,this.y+=e.y,this}addScalar(e){return this.x+=e,this.y+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this}subScalar(e){return this.x-=e,this.y-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this}multiply(e){return this.x*=e.x,this.y*=e.y,this}multiplyScalar(e){return this.x*=e,this.y*=e,this}divide(e){return this.x/=e.x,this.y/=e.y,this}divideScalar(e){return this.multiplyScalar(1/e)}applyMatrix3(e){const t=this.x,r=this.y,o=e.elements;return this.x=o[0]*t+o[3]*r+o[6],this.y=o[1]*t+o[4]*r+o[7],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this}clamp(e,t){return this.x=Math.max(e.x,Math.min(t.x,this.x)),this.y=Math.max(e.y,Math.min(t.y,this.y)),this}clampScalar(e,t){return this.x=Math.max(e,Math.min(t,this.x)),this.y=Math.max(e,Math.min(t,this.y)),this}clampLength(e,t){const r=this.length();return this.divideScalar(r||1).multiplyScalar(Math.max(e,Math.min(t,r)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(e){return this.x*e.x+this.y*e.y}cross(e){return this.x*e.y-this.y*e.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(e){const t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;const r=this.dot(e)/t;return Math.acos(vn(r,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){const t=this.x-e.x,r=this.y-e.y;return t*t+r*r}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this}lerpVectors(e,t,r){return this.x=e.x+(t.x-e.x)*r,this.y=e.y+(t.y-e.y)*r,this}equals(e){return e.x===this.x&&e.y===this.y}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this}rotateAround(e,t){const r=Math.cos(t),o=Math.sin(t),l=this.x-e.x,d=this.y-e.y;return this.x=l*r-d*o+e.x,this.y=l*o+d*r+e.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}}class ft{constructor(e,t,r,o,l,d,u,h,g){ft.prototype.isMatrix3=!0,this.elements=[1,0,0,0,1,0,0,0,1],e!==void 0&&this.set(e,t,r,o,l,d,u,h,g)}set(e,t,r,o,l,d,u,h,g){const v=this.elements;return v[0]=e,v[1]=o,v[2]=u,v[3]=t,v[4]=l,v[5]=h,v[6]=r,v[7]=d,v[8]=g,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(e){const t=this.elements,r=e.elements;return t[0]=r[0],t[1]=r[1],t[2]=r[2],t[3]=r[3],t[4]=r[4],t[5]=r[5],t[6]=r[6],t[7]=r[7],t[8]=r[8],this}extractBasis(e,t,r){return e.setFromMatrix3Column(this,0),t.setFromMatrix3Column(this,1),r.setFromMatrix3Column(this,2),this}setFromMatrix4(e){const t=e.elements;return this.set(t[0],t[4],t[8],t[1],t[5],t[9],t[2],t[6],t[10]),this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){const r=e.elements,o=t.elements,l=this.elements,d=r[0],u=r[3],h=r[6],g=r[1],v=r[4],_=r[7],y=r[2],M=r[5],E=r[8],w=o[0],S=o[3],p=o[6],N=o[1],C=o[4],T=o[7],B=o[2],O=o[5],I=o[8];return l[0]=d*w+u*N+h*B,l[3]=d*S+u*C+h*O,l[6]=d*p+u*T+h*I,l[1]=g*w+v*N+_*B,l[4]=g*S+v*C+_*O,l[7]=g*p+v*T+_*I,l[2]=y*w+M*N+E*B,l[5]=y*S+M*C+E*O,l[8]=y*p+M*T+E*I,this}multiplyScalar(e){const t=this.elements;return t[0]*=e,t[3]*=e,t[6]*=e,t[1]*=e,t[4]*=e,t[7]*=e,t[2]*=e,t[5]*=e,t[8]*=e,this}determinant(){const e=this.elements,t=e[0],r=e[1],o=e[2],l=e[3],d=e[4],u=e[5],h=e[6],g=e[7],v=e[8];return t*d*v-t*u*g-r*l*v+r*u*h+o*l*g-o*d*h}invert(){const e=this.elements,t=e[0],r=e[1],o=e[2],l=e[3],d=e[4],u=e[5],h=e[6],g=e[7],v=e[8],_=v*d-u*g,y=u*h-v*l,M=g*l-d*h,E=t*_+r*y+o*M;if(E===0)return this.set(0,0,0,0,0,0,0,0,0);const w=1/E;return e[0]=_*w,e[1]=(o*g-v*r)*w,e[2]=(u*r-o*d)*w,e[3]=y*w,e[4]=(v*t-o*h)*w,e[5]=(o*l-u*t)*w,e[6]=M*w,e[7]=(r*h-g*t)*w,e[8]=(d*t-r*l)*w,this}transpose(){let e;const t=this.elements;return e=t[1],t[1]=t[3],t[3]=e,e=t[2],t[2]=t[6],t[6]=e,e=t[5],t[5]=t[7],t[7]=e,this}getNormalMatrix(e){return this.setFromMatrix4(e).invert().transpose()}transposeIntoArray(e){const t=this.elements;return e[0]=t[0],e[1]=t[3],e[2]=t[6],e[3]=t[1],e[4]=t[4],e[5]=t[7],e[6]=t[2],e[7]=t[5],e[8]=t[8],this}setUvTransform(e,t,r,o,l,d,u){const h=Math.cos(l),g=Math.sin(l);return this.set(r*h,r*g,-r*(h*d+g*u)+d+e,-o*g,o*h,-o*(-g*d+h*u)+u+t,0,0,1),this}scale(e,t){return this.premultiply(md.makeScale(e,t)),this}rotate(e){return this.premultiply(md.makeRotation(-e)),this}translate(e,t){return this.premultiply(md.makeTranslation(e,t)),this}makeTranslation(e,t){return e.isVector2?this.set(1,0,e.x,0,1,e.y,0,0,1):this.set(1,0,e,0,1,t,0,0,1),this}makeRotation(e){const t=Math.cos(e),r=Math.sin(e);return this.set(t,-r,0,r,t,0,0,0,1),this}makeScale(e,t){return this.set(e,0,0,0,t,0,0,0,1),this}equals(e){const t=this.elements,r=e.elements;for(let o=0;o<9;o++)if(t[o]!==r[o])return!1;return!0}fromArray(e,t=0){for(let r=0;r<9;r++)this.elements[r]=e[r+t];return this}toArray(e=[],t=0){const r=this.elements;return e[t]=r[0],e[t+1]=r[1],e[t+2]=r[2],e[t+3]=r[3],e[t+4]=r[4],e[t+5]=r[5],e[t+6]=r[6],e[t+7]=r[7],e[t+8]=r[8],e}clone(){return new this.constructor().fromArray(this.elements)}}const md=new ft;function Fg(s){for(let e=s.length-1;e>=0;--e)if(s[e]>=65535)return!0;return!1}function vc(s){return document.createElementNS("http://www.w3.org/1999/xhtml",s)}function By(){const s=vc("canvas");return s.style.display="block",s}const Km={};function la(s){s in Km||(Km[s]=!0,console.warn(s))}function Hy(s,e,t){return new Promise(function(r,o){function l(){switch(s.clientWaitSync(e,s.SYNC_FLUSH_COMMANDS_BIT,0)){case s.WAIT_FAILED:o();break;case s.TIMEOUT_EXPIRED:setTimeout(l,t);break;default:r()}}setTimeout(l,t)})}function jy(s){const e=s.elements;e[2]=.5*e[2]+.5*e[3],e[6]=.5*e[6]+.5*e[7],e[10]=.5*e[10]+.5*e[11],e[14]=.5*e[14]+.5*e[15]}function Vy(s){const e=s.elements;e[11]===-1?(e[10]=-e[10]-1,e[14]=-e[14]):(e[10]=-e[10],e[14]=-e[14]+1)}const At={enabled:!0,workingColorSpace:yo,spaces:{},convert:function(s,e,t){return this.enabled===!1||e===t||!e||!t||(this.spaces[e].transfer===Ut&&(s.r=ir(s.r),s.g=ir(s.g),s.b=ir(s.b)),this.spaces[e].primaries!==this.spaces[t].primaries&&(s.applyMatrix3(this.spaces[e].toXYZ),s.applyMatrix3(this.spaces[t].fromXYZ)),this.spaces[t].transfer===Ut&&(s.r=ho(s.r),s.g=ho(s.g),s.b=ho(s.b))),s},fromWorkingColorSpace:function(s,e){return this.convert(s,this.workingColorSpace,e)},toWorkingColorSpace:function(s,e){return this.convert(s,e,this.workingColorSpace)},getPrimaries:function(s){return this.spaces[s].primaries},getTransfer:function(s){return s===Dr?bc:this.spaces[s].transfer},getLuminanceCoefficients:function(s,e=this.workingColorSpace){return s.fromArray(this.spaces[e].luminanceCoefficients)},define:function(s){Object.assign(this.spaces,s)},_getMatrix:function(s,e,t){return s.copy(this.spaces[e].toXYZ).multiply(this.spaces[t].fromXYZ)},_getDrawingBufferColorSpace:function(s){return this.spaces[s].outputColorSpaceConfig.drawingBufferColorSpace},_getUnpackColorSpace:function(s=this.workingColorSpace){return this.spaces[s].workingColorSpaceConfig.unpackColorSpace}};function ir(s){return s<.04045?s*.0773993808:Math.pow(s*.9478672986+.0521327014,2.4)}function ho(s){return s<.0031308?s*12.92:1.055*Math.pow(s,.41666)-.055}const Zm=[.64,.33,.3,.6,.15,.06],Jm=[.2126,.7152,.0722],Qm=[.3127,.329],e0=new ft().set(.4123908,.3575843,.1804808,.212639,.7151687,.0721923,.0193308,.1191948,.9505322),t0=new ft().set(3.2409699,-1.5373832,-.4986108,-.9692436,1.8759675,.0415551,.0556301,-.203977,1.0569715);At.define({[yo]:{primaries:Zm,whitePoint:Qm,transfer:bc,toXYZ:e0,fromXYZ:t0,luminanceCoefficients:Jm,workingColorSpaceConfig:{unpackColorSpace:ai},outputColorSpaceConfig:{drawingBufferColorSpace:ai}},[ai]:{primaries:Zm,whitePoint:Qm,transfer:Ut,toXYZ:e0,fromXYZ:t0,luminanceCoefficients:Jm,outputColorSpaceConfig:{drawingBufferColorSpace:ai}}});let js;class Gy{static getDataURL(e){if(/^data:/i.test(e.src)||typeof HTMLCanvasElement>"u")return e.src;let t;if(e instanceof HTMLCanvasElement)t=e;else{js===void 0&&(js=vc("canvas")),js.width=e.width,js.height=e.height;const r=js.getContext("2d");e instanceof ImageData?r.putImageData(e,0,0):r.drawImage(e,0,0,e.width,e.height),t=js}return t.width>2048||t.height>2048?(console.warn("THREE.ImageUtils.getDataURL: Image converted to jpg for performance reasons",e),t.toDataURL("image/jpeg",.6)):t.toDataURL("image/png")}static sRGBToLinear(e){if(typeof HTMLImageElement<"u"&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&e instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&e instanceof ImageBitmap){const t=vc("canvas");t.width=e.width,t.height=e.height;const r=t.getContext("2d");r.drawImage(e,0,0,e.width,e.height);const o=r.getImageData(0,0,e.width,e.height),l=o.data;for(let d=0;d<l.length;d++)l[d]=ir(l[d]/255)*255;return r.putImageData(o,0,0),t}else if(e.data){const t=e.data.slice(0);for(let r=0;r<t.length;r++)t instanceof Uint8Array||t instanceof Uint8ClampedArray?t[r]=Math.floor(ir(t[r]/255)*255):t[r]=ir(t[r]);return{data:t,width:e.width,height:e.height}}else return console.warn("THREE.ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied."),e}}let Wy=0;class zg{constructor(e=null){this.isSource=!0,Object.defineProperty(this,"id",{value:Wy++}),this.uuid=nr(),this.data=e,this.dataReady=!0,this.version=0}set needsUpdate(e){e===!0&&this.version++}toJSON(e){const t=e===void 0||typeof e=="string";if(!t&&e.images[this.uuid]!==void 0)return e.images[this.uuid];const r={uuid:this.uuid,url:""},o=this.data;if(o!==null){let l;if(Array.isArray(o)){l=[];for(let d=0,u=o.length;d<u;d++)o[d].isDataTexture?l.push(gd(o[d].image)):l.push(gd(o[d]))}else l=gd(o);r.url=l}return t||(e.images[this.uuid]=r),r}}function gd(s){return typeof HTMLImageElement<"u"&&s instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&s instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&s instanceof ImageBitmap?Gy.getDataURL(s):s.data?{data:Array.from(s.data),width:s.width,height:s.height,type:s.data.constructor.name}:(console.warn("THREE.Texture: Unable to serialize Texture."),{})}let Xy=0;class In extends ms{constructor(e=In.DEFAULT_IMAGE,t=In.DEFAULT_MAPPING,r=ls,o=ls,l=Di,d=cs,u=Mi,h=rr,g=In.DEFAULT_ANISOTROPY,v=Dr){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:Xy++}),this.uuid=nr(),this.name="",this.source=new zg(e),this.mipmaps=[],this.mapping=t,this.channel=0,this.wrapS=r,this.wrapT=o,this.magFilter=l,this.minFilter=d,this.anisotropy=g,this.format=u,this.internalFormat=null,this.type=h,this.offset=new Ce(0,0),this.repeat=new Ce(1,1),this.center=new Ce(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new ft,this.generateMipmaps=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,this.colorSpace=v,this.userData={},this.version=0,this.onUpdate=null,this.isRenderTargetTexture=!1,this.pmremVersion=0}get image(){return this.source.data}set image(e=null){this.source.data=e}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}clone(){return new this.constructor().copy(this)}copy(e){return this.name=e.name,this.source=e.source,this.mipmaps=e.mipmaps.slice(0),this.mapping=e.mapping,this.channel=e.channel,this.wrapS=e.wrapS,this.wrapT=e.wrapT,this.magFilter=e.magFilter,this.minFilter=e.minFilter,this.anisotropy=e.anisotropy,this.format=e.format,this.internalFormat=e.internalFormat,this.type=e.type,this.offset.copy(e.offset),this.repeat.copy(e.repeat),this.center.copy(e.center),this.rotation=e.rotation,this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrix.copy(e.matrix),this.generateMipmaps=e.generateMipmaps,this.premultiplyAlpha=e.premultiplyAlpha,this.flipY=e.flipY,this.unpackAlignment=e.unpackAlignment,this.colorSpace=e.colorSpace,this.userData=JSON.parse(JSON.stringify(e.userData)),this.needsUpdate=!0,this}toJSON(e){const t=e===void 0||typeof e=="string";if(!t&&e.textures[this.uuid]!==void 0)return e.textures[this.uuid];const r={metadata:{version:4.6,type:"Texture",generator:"Texture.toJSON"},uuid:this.uuid,name:this.name,image:this.source.toJSON(e).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(r.userData=this.userData),t||(e.textures[this.uuid]=r),r}dispose(){this.dispatchEvent({type:"dispose"})}transformUv(e){if(this.mapping!==bg)return e;if(e.applyMatrix3(this.matrix),e.x<0||e.x>1)switch(this.wrapS){case ah:e.x=e.x-Math.floor(e.x);break;case ls:e.x=e.x<0?0:1;break;case lh:Math.abs(Math.floor(e.x)%2)===1?e.x=Math.ceil(e.x)-e.x:e.x=e.x-Math.floor(e.x);break}if(e.y<0||e.y>1)switch(this.wrapT){case ah:e.y=e.y-Math.floor(e.y);break;case ls:e.y=e.y<0?0:1;break;case lh:Math.abs(Math.floor(e.y)%2)===1?e.y=Math.ceil(e.y)-e.y:e.y=e.y-Math.floor(e.y);break}return this.flipY&&(e.y=1-e.y),e}set needsUpdate(e){e===!0&&(this.version++,this.source.needsUpdate=!0)}set needsPMREMUpdate(e){e===!0&&this.pmremVersion++}}In.DEFAULT_IMAGE=null;In.DEFAULT_MAPPING=bg;In.DEFAULT_ANISOTROPY=1;class Jt{constructor(e=0,t=0,r=0,o=1){Jt.prototype.isVector4=!0,this.x=e,this.y=t,this.z=r,this.w=o}get width(){return this.z}set width(e){this.z=e}get height(){return this.w}set height(e){this.w=e}set(e,t,r,o){return this.x=e,this.y=t,this.z=r,this.w=o,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this.w=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setW(e){return this.w=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;case 3:this.w=t;break;default:throw new Error("index is out of range: "+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw new Error("index is out of range: "+e)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this.w=e.w!==void 0?e.w:1,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this.w+=e.w,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this.w+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this.w=e.w+t.w,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this.w+=e.w*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this.w-=e.w,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this.w-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this.w=e.w-t.w,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this.w*=e.w,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this.w*=e,this}applyMatrix4(e){const t=this.x,r=this.y,o=this.z,l=this.w,d=e.elements;return this.x=d[0]*t+d[4]*r+d[8]*o+d[12]*l,this.y=d[1]*t+d[5]*r+d[9]*o+d[13]*l,this.z=d[2]*t+d[6]*r+d[10]*o+d[14]*l,this.w=d[3]*t+d[7]*r+d[11]*o+d[15]*l,this}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this.w/=e.w,this}divideScalar(e){return this.multiplyScalar(1/e)}setAxisAngleFromQuaternion(e){this.w=2*Math.acos(e.w);const t=Math.sqrt(1-e.w*e.w);return t<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=e.x/t,this.y=e.y/t,this.z=e.z/t),this}setAxisAngleFromRotationMatrix(e){let t,r,o,l;const h=e.elements,g=h[0],v=h[4],_=h[8],y=h[1],M=h[5],E=h[9],w=h[2],S=h[6],p=h[10];if(Math.abs(v-y)<.01&&Math.abs(_-w)<.01&&Math.abs(E-S)<.01){if(Math.abs(v+y)<.1&&Math.abs(_+w)<.1&&Math.abs(E+S)<.1&&Math.abs(g+M+p-3)<.1)return this.set(1,0,0,0),this;t=Math.PI;const C=(g+1)/2,T=(M+1)/2,B=(p+1)/2,O=(v+y)/4,I=(_+w)/4,U=(E+S)/4;return C>T&&C>B?C<.01?(r=0,o=.707106781,l=.707106781):(r=Math.sqrt(C),o=O/r,l=I/r):T>B?T<.01?(r=.707106781,o=0,l=.707106781):(o=Math.sqrt(T),r=O/o,l=U/o):B<.01?(r=.707106781,o=.707106781,l=0):(l=Math.sqrt(B),r=I/l,o=U/l),this.set(r,o,l,t),this}let N=Math.sqrt((S-E)*(S-E)+(_-w)*(_-w)+(y-v)*(y-v));return Math.abs(N)<.001&&(N=1),this.x=(S-E)/N,this.y=(_-w)/N,this.z=(y-v)/N,this.w=Math.acos((g+M+p-1)/2),this}setFromMatrixPosition(e){const t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this.w=t[15],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this.w=Math.min(this.w,e.w),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this.w=Math.max(this.w,e.w),this}clamp(e,t){return this.x=Math.max(e.x,Math.min(t.x,this.x)),this.y=Math.max(e.y,Math.min(t.y,this.y)),this.z=Math.max(e.z,Math.min(t.z,this.z)),this.w=Math.max(e.w,Math.min(t.w,this.w)),this}clampScalar(e,t){return this.x=Math.max(e,Math.min(t,this.x)),this.y=Math.max(e,Math.min(t,this.y)),this.z=Math.max(e,Math.min(t,this.z)),this.w=Math.max(e,Math.min(t,this.w)),this}clampLength(e,t){const r=this.length();return this.divideScalar(r||1).multiplyScalar(Math.max(e,Math.min(t,r)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z+this.w*e.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this.w+=(e.w-this.w)*t,this}lerpVectors(e,t,r){return this.x=e.x+(t.x-e.x)*r,this.y=e.y+(t.y-e.y)*r,this.z=e.z+(t.z-e.z)*r,this.w=e.w+(t.w-e.w)*r,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z&&e.w===this.w}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this.w=e[t+3],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e[t+3]=this.w,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this.w=e.getW(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}}class Yy extends ms{constructor(e=1,t=1,r={}){super(),this.isRenderTarget=!0,this.width=e,this.height=t,this.depth=1,this.scissor=new Jt(0,0,e,t),this.scissorTest=!1,this.viewport=new Jt(0,0,e,t);const o={width:e,height:t,depth:1};r=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:Di,depthBuffer:!0,stencilBuffer:!1,resolveDepthBuffer:!0,resolveStencilBuffer:!0,depthTexture:null,samples:0,count:1},r);const l=new In(o,r.mapping,r.wrapS,r.wrapT,r.magFilter,r.minFilter,r.format,r.type,r.anisotropy,r.colorSpace);l.flipY=!1,l.generateMipmaps=r.generateMipmaps,l.internalFormat=r.internalFormat,this.textures=[];const d=r.count;for(let u=0;u<d;u++)this.textures[u]=l.clone(),this.textures[u].isRenderTargetTexture=!0;this.depthBuffer=r.depthBuffer,this.stencilBuffer=r.stencilBuffer,this.resolveDepthBuffer=r.resolveDepthBuffer,this.resolveStencilBuffer=r.resolveStencilBuffer,this.depthTexture=r.depthTexture,this.samples=r.samples}get texture(){return this.textures[0]}set texture(e){this.textures[0]=e}setSize(e,t,r=1){if(this.width!==e||this.height!==t||this.depth!==r){this.width=e,this.height=t,this.depth=r;for(let o=0,l=this.textures.length;o<l;o++)this.textures[o].image.width=e,this.textures[o].image.height=t,this.textures[o].image.depth=r;this.dispose()}this.viewport.set(0,0,e,t),this.scissor.set(0,0,e,t)}clone(){return new this.constructor().copy(this)}copy(e){this.width=e.width,this.height=e.height,this.depth=e.depth,this.scissor.copy(e.scissor),this.scissorTest=e.scissorTest,this.viewport.copy(e.viewport),this.textures.length=0;for(let r=0,o=e.textures.length;r<o;r++)this.textures[r]=e.textures[r].clone(),this.textures[r].isRenderTargetTexture=!0;const t=Object.assign({},e.texture.image);return this.texture.source=new zg(t),this.depthBuffer=e.depthBuffer,this.stencilBuffer=e.stencilBuffer,this.resolveDepthBuffer=e.resolveDepthBuffer,this.resolveStencilBuffer=e.resolveStencilBuffer,e.depthTexture!==null&&(this.depthTexture=e.depthTexture.clone()),this.samples=e.samples,this}dispose(){this.dispatchEvent({type:"dispose"})}}class ds extends Yy{constructor(e=1,t=1,r={}){super(e,t,r),this.isWebGLRenderTarget=!0}}class Bg extends In{constructor(e=null,t=1,r=1,o=1){super(null),this.isDataArrayTexture=!0,this.image={data:e,width:t,height:r,depth:o},this.magFilter=Ei,this.minFilter=Ei,this.wrapR=ls,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1,this.layerUpdates=new Set}addLayerUpdate(e){this.layerUpdates.add(e)}clearLayerUpdates(){this.layerUpdates.clear()}}class $y extends In{constructor(e=null,t=1,r=1,o=1){super(null),this.isData3DTexture=!0,this.image={data:e,width:t,height:r,depth:o},this.magFilter=Ei,this.minFilter=Ei,this.wrapR=ls,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}}class hs{constructor(e=0,t=0,r=0,o=1){this.isQuaternion=!0,this._x=e,this._y=t,this._z=r,this._w=o}static slerpFlat(e,t,r,o,l,d,u){let h=r[o+0],g=r[o+1],v=r[o+2],_=r[o+3];const y=l[d+0],M=l[d+1],E=l[d+2],w=l[d+3];if(u===0){e[t+0]=h,e[t+1]=g,e[t+2]=v,e[t+3]=_;return}if(u===1){e[t+0]=y,e[t+1]=M,e[t+2]=E,e[t+3]=w;return}if(_!==w||h!==y||g!==M||v!==E){let S=1-u;const p=h*y+g*M+v*E+_*w,N=p>=0?1:-1,C=1-p*p;if(C>Number.EPSILON){const B=Math.sqrt(C),O=Math.atan2(B,p*N);S=Math.sin(S*O)/B,u=Math.sin(u*O)/B}const T=u*N;if(h=h*S+y*T,g=g*S+M*T,v=v*S+E*T,_=_*S+w*T,S===1-u){const B=1/Math.sqrt(h*h+g*g+v*v+_*_);h*=B,g*=B,v*=B,_*=B}}e[t]=h,e[t+1]=g,e[t+2]=v,e[t+3]=_}static multiplyQuaternionsFlat(e,t,r,o,l,d){const u=r[o],h=r[o+1],g=r[o+2],v=r[o+3],_=l[d],y=l[d+1],M=l[d+2],E=l[d+3];return e[t]=u*E+v*_+h*M-g*y,e[t+1]=h*E+v*y+g*_-u*M,e[t+2]=g*E+v*M+u*y-h*_,e[t+3]=v*E-u*_-h*y-g*M,e}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get w(){return this._w}set w(e){this._w=e,this._onChangeCallback()}set(e,t,r,o){return this._x=e,this._y=t,this._z=r,this._w=o,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(e){return this._x=e.x,this._y=e.y,this._z=e.z,this._w=e.w,this._onChangeCallback(),this}setFromEuler(e,t=!0){const r=e._x,o=e._y,l=e._z,d=e._order,u=Math.cos,h=Math.sin,g=u(r/2),v=u(o/2),_=u(l/2),y=h(r/2),M=h(o/2),E=h(l/2);switch(d){case"XYZ":this._x=y*v*_+g*M*E,this._y=g*M*_-y*v*E,this._z=g*v*E+y*M*_,this._w=g*v*_-y*M*E;break;case"YXZ":this._x=y*v*_+g*M*E,this._y=g*M*_-y*v*E,this._z=g*v*E-y*M*_,this._w=g*v*_+y*M*E;break;case"ZXY":this._x=y*v*_-g*M*E,this._y=g*M*_+y*v*E,this._z=g*v*E+y*M*_,this._w=g*v*_-y*M*E;break;case"ZYX":this._x=y*v*_-g*M*E,this._y=g*M*_+y*v*E,this._z=g*v*E-y*M*_,this._w=g*v*_+y*M*E;break;case"YZX":this._x=y*v*_+g*M*E,this._y=g*M*_+y*v*E,this._z=g*v*E-y*M*_,this._w=g*v*_-y*M*E;break;case"XZY":this._x=y*v*_-g*M*E,this._y=g*M*_-y*v*E,this._z=g*v*E+y*M*_,this._w=g*v*_+y*M*E;break;default:console.warn("THREE.Quaternion: .setFromEuler() encountered an unknown order: "+d)}return t===!0&&this._onChangeCallback(),this}setFromAxisAngle(e,t){const r=t/2,o=Math.sin(r);return this._x=e.x*o,this._y=e.y*o,this._z=e.z*o,this._w=Math.cos(r),this._onChangeCallback(),this}setFromRotationMatrix(e){const t=e.elements,r=t[0],o=t[4],l=t[8],d=t[1],u=t[5],h=t[9],g=t[2],v=t[6],_=t[10],y=r+u+_;if(y>0){const M=.5/Math.sqrt(y+1);this._w=.25/M,this._x=(v-h)*M,this._y=(l-g)*M,this._z=(d-o)*M}else if(r>u&&r>_){const M=2*Math.sqrt(1+r-u-_);this._w=(v-h)/M,this._x=.25*M,this._y=(o+d)/M,this._z=(l+g)/M}else if(u>_){const M=2*Math.sqrt(1+u-r-_);this._w=(l-g)/M,this._x=(o+d)/M,this._y=.25*M,this._z=(h+v)/M}else{const M=2*Math.sqrt(1+_-r-u);this._w=(d-o)/M,this._x=(l+g)/M,this._y=(h+v)/M,this._z=.25*M}return this._onChangeCallback(),this}setFromUnitVectors(e,t){let r=e.dot(t)+1;return r<Number.EPSILON?(r=0,Math.abs(e.x)>Math.abs(e.z)?(this._x=-e.y,this._y=e.x,this._z=0,this._w=r):(this._x=0,this._y=-e.z,this._z=e.y,this._w=r)):(this._x=e.y*t.z-e.z*t.y,this._y=e.z*t.x-e.x*t.z,this._z=e.x*t.y-e.y*t.x,this._w=r),this.normalize()}angleTo(e){return 2*Math.acos(Math.abs(vn(this.dot(e),-1,1)))}rotateTowards(e,t){const r=this.angleTo(e);if(r===0)return this;const o=Math.min(1,t/r);return this.slerp(e,o),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(e){return this._x*e._x+this._y*e._y+this._z*e._z+this._w*e._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let e=this.length();return e===0?(this._x=0,this._y=0,this._z=0,this._w=1):(e=1/e,this._x=this._x*e,this._y=this._y*e,this._z=this._z*e,this._w=this._w*e),this._onChangeCallback(),this}multiply(e){return this.multiplyQuaternions(this,e)}premultiply(e){return this.multiplyQuaternions(e,this)}multiplyQuaternions(e,t){const r=e._x,o=e._y,l=e._z,d=e._w,u=t._x,h=t._y,g=t._z,v=t._w;return this._x=r*v+d*u+o*g-l*h,this._y=o*v+d*h+l*u-r*g,this._z=l*v+d*g+r*h-o*u,this._w=d*v-r*u-o*h-l*g,this._onChangeCallback(),this}slerp(e,t){if(t===0)return this;if(t===1)return this.copy(e);const r=this._x,o=this._y,l=this._z,d=this._w;let u=d*e._w+r*e._x+o*e._y+l*e._z;if(u<0?(this._w=-e._w,this._x=-e._x,this._y=-e._y,this._z=-e._z,u=-u):this.copy(e),u>=1)return this._w=d,this._x=r,this._y=o,this._z=l,this;const h=1-u*u;if(h<=Number.EPSILON){const M=1-t;return this._w=M*d+t*this._w,this._x=M*r+t*this._x,this._y=M*o+t*this._y,this._z=M*l+t*this._z,this.normalize(),this}const g=Math.sqrt(h),v=Math.atan2(g,u),_=Math.sin((1-t)*v)/g,y=Math.sin(t*v)/g;return this._w=d*_+this._w*y,this._x=r*_+this._x*y,this._y=o*_+this._y*y,this._z=l*_+this._z*y,this._onChangeCallback(),this}slerpQuaternions(e,t,r){return this.copy(e).slerp(t,r)}random(){const e=2*Math.PI*Math.random(),t=2*Math.PI*Math.random(),r=Math.random(),o=Math.sqrt(1-r),l=Math.sqrt(r);return this.set(o*Math.sin(e),o*Math.cos(e),l*Math.sin(t),l*Math.cos(t))}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._w===this._w}fromArray(e,t=0){return this._x=e[t],this._y=e[t+1],this._z=e[t+2],this._w=e[t+3],this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._w,e}fromBufferAttribute(e,t){return this._x=e.getX(t),this._y=e.getY(t),this._z=e.getZ(t),this._w=e.getW(t),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}}class V{constructor(e=0,t=0,r=0){V.prototype.isVector3=!0,this.x=e,this.y=t,this.z=r}set(e,t,r){return r===void 0&&(r=this.z),this.x=e,this.y=t,this.z=r,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;default:throw new Error("index is out of range: "+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw new Error("index is out of range: "+e)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this}multiplyVectors(e,t){return this.x=e.x*t.x,this.y=e.y*t.y,this.z=e.z*t.z,this}applyEuler(e){return this.applyQuaternion(n0.setFromEuler(e))}applyAxisAngle(e,t){return this.applyQuaternion(n0.setFromAxisAngle(e,t))}applyMatrix3(e){const t=this.x,r=this.y,o=this.z,l=e.elements;return this.x=l[0]*t+l[3]*r+l[6]*o,this.y=l[1]*t+l[4]*r+l[7]*o,this.z=l[2]*t+l[5]*r+l[8]*o,this}applyNormalMatrix(e){return this.applyMatrix3(e).normalize()}applyMatrix4(e){const t=this.x,r=this.y,o=this.z,l=e.elements,d=1/(l[3]*t+l[7]*r+l[11]*o+l[15]);return this.x=(l[0]*t+l[4]*r+l[8]*o+l[12])*d,this.y=(l[1]*t+l[5]*r+l[9]*o+l[13])*d,this.z=(l[2]*t+l[6]*r+l[10]*o+l[14])*d,this}applyQuaternion(e){const t=this.x,r=this.y,o=this.z,l=e.x,d=e.y,u=e.z,h=e.w,g=2*(d*o-u*r),v=2*(u*t-l*o),_=2*(l*r-d*t);return this.x=t+h*g+d*_-u*v,this.y=r+h*v+u*g-l*_,this.z=o+h*_+l*v-d*g,this}project(e){return this.applyMatrix4(e.matrixWorldInverse).applyMatrix4(e.projectionMatrix)}unproject(e){return this.applyMatrix4(e.projectionMatrixInverse).applyMatrix4(e.matrixWorld)}transformDirection(e){const t=this.x,r=this.y,o=this.z,l=e.elements;return this.x=l[0]*t+l[4]*r+l[8]*o,this.y=l[1]*t+l[5]*r+l[9]*o,this.z=l[2]*t+l[6]*r+l[10]*o,this.normalize()}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this}divideScalar(e){return this.multiplyScalar(1/e)}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this}clamp(e,t){return this.x=Math.max(e.x,Math.min(t.x,this.x)),this.y=Math.max(e.y,Math.min(t.y,this.y)),this.z=Math.max(e.z,Math.min(t.z,this.z)),this}clampScalar(e,t){return this.x=Math.max(e,Math.min(t,this.x)),this.y=Math.max(e,Math.min(t,this.y)),this.z=Math.max(e,Math.min(t,this.z)),this}clampLength(e,t){const r=this.length();return this.divideScalar(r||1).multiplyScalar(Math.max(e,Math.min(t,r)))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this}lerpVectors(e,t,r){return this.x=e.x+(t.x-e.x)*r,this.y=e.y+(t.y-e.y)*r,this.z=e.z+(t.z-e.z)*r,this}cross(e){return this.crossVectors(this,e)}crossVectors(e,t){const r=e.x,o=e.y,l=e.z,d=t.x,u=t.y,h=t.z;return this.x=o*h-l*u,this.y=l*d-r*h,this.z=r*u-o*d,this}projectOnVector(e){const t=e.lengthSq();if(t===0)return this.set(0,0,0);const r=e.dot(this)/t;return this.copy(e).multiplyScalar(r)}projectOnPlane(e){return xd.copy(this).projectOnVector(e),this.sub(xd)}reflect(e){return this.sub(xd.copy(e).multiplyScalar(2*this.dot(e)))}angleTo(e){const t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;const r=this.dot(e)/t;return Math.acos(vn(r,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){const t=this.x-e.x,r=this.y-e.y,o=this.z-e.z;return t*t+r*r+o*o}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)+Math.abs(this.z-e.z)}setFromSpherical(e){return this.setFromSphericalCoords(e.radius,e.phi,e.theta)}setFromSphericalCoords(e,t,r){const o=Math.sin(t)*e;return this.x=o*Math.sin(r),this.y=Math.cos(t)*e,this.z=o*Math.cos(r),this}setFromCylindrical(e){return this.setFromCylindricalCoords(e.radius,e.theta,e.y)}setFromCylindricalCoords(e,t,r){return this.x=e*Math.sin(t),this.y=r,this.z=e*Math.cos(t),this}setFromMatrixPosition(e){const t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this}setFromMatrixScale(e){const t=this.setFromMatrixColumn(e,0).length(),r=this.setFromMatrixColumn(e,1).length(),o=this.setFromMatrixColumn(e,2).length();return this.x=t,this.y=r,this.z=o,this}setFromMatrixColumn(e,t){return this.fromArray(e.elements,t*4)}setFromMatrix3Column(e,t){return this.fromArray(e.elements,t*3)}setFromEuler(e){return this.x=e._x,this.y=e._y,this.z=e._z,this}setFromColor(e){return this.x=e.r,this.y=e.g,this.z=e.b,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){const e=Math.random()*Math.PI*2,t=Math.random()*2-1,r=Math.sqrt(1-t*t);return this.x=r*Math.cos(e),this.y=t,this.z=r*Math.sin(e),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}}const xd=new V,n0=new hs;class wa{constructor(e=new V(1/0,1/0,1/0),t=new V(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=e,this.max=t}set(e,t){return this.min.copy(e),this.max.copy(t),this}setFromArray(e){this.makeEmpty();for(let t=0,r=e.length;t<r;t+=3)this.expandByPoint(_i.fromArray(e,t));return this}setFromBufferAttribute(e){this.makeEmpty();for(let t=0,r=e.count;t<r;t++)this.expandByPoint(_i.fromBufferAttribute(e,t));return this}setFromPoints(e){this.makeEmpty();for(let t=0,r=e.length;t<r;t++)this.expandByPoint(e[t]);return this}setFromCenterAndSize(e,t){const r=_i.copy(t).multiplyScalar(.5);return this.min.copy(e).sub(r),this.max.copy(e).add(r),this}setFromObject(e,t=!1){return this.makeEmpty(),this.expandByObject(e,t)}clone(){return new this.constructor().copy(this)}copy(e){return this.min.copy(e.min),this.max.copy(e.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(e){return this.isEmpty()?e.set(0,0,0):e.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(e){return this.isEmpty()?e.set(0,0,0):e.subVectors(this.max,this.min)}expandByPoint(e){return this.min.min(e),this.max.max(e),this}expandByVector(e){return this.min.sub(e),this.max.add(e),this}expandByScalar(e){return this.min.addScalar(-e),this.max.addScalar(e),this}expandByObject(e,t=!1){e.updateWorldMatrix(!1,!1);const r=e.geometry;if(r!==void 0){const l=r.getAttribute("position");if(t===!0&&l!==void 0&&e.isInstancedMesh!==!0)for(let d=0,u=l.count;d<u;d++)e.isMesh===!0?e.getVertexPosition(d,_i):_i.fromBufferAttribute(l,d),_i.applyMatrix4(e.matrixWorld),this.expandByPoint(_i);else e.boundingBox!==void 0?(e.boundingBox===null&&e.computeBoundingBox(),Ll.copy(e.boundingBox)):(r.boundingBox===null&&r.computeBoundingBox(),Ll.copy(r.boundingBox)),Ll.applyMatrix4(e.matrixWorld),this.union(Ll)}const o=e.children;for(let l=0,d=o.length;l<d;l++)this.expandByObject(o[l],t);return this}containsPoint(e){return e.x>=this.min.x&&e.x<=this.max.x&&e.y>=this.min.y&&e.y<=this.max.y&&e.z>=this.min.z&&e.z<=this.max.z}containsBox(e){return this.min.x<=e.min.x&&e.max.x<=this.max.x&&this.min.y<=e.min.y&&e.max.y<=this.max.y&&this.min.z<=e.min.z&&e.max.z<=this.max.z}getParameter(e,t){return t.set((e.x-this.min.x)/(this.max.x-this.min.x),(e.y-this.min.y)/(this.max.y-this.min.y),(e.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(e){return e.max.x>=this.min.x&&e.min.x<=this.max.x&&e.max.y>=this.min.y&&e.min.y<=this.max.y&&e.max.z>=this.min.z&&e.min.z<=this.max.z}intersectsSphere(e){return this.clampPoint(e.center,_i),_i.distanceToSquared(e.center)<=e.radius*e.radius}intersectsPlane(e){let t,r;return e.normal.x>0?(t=e.normal.x*this.min.x,r=e.normal.x*this.max.x):(t=e.normal.x*this.max.x,r=e.normal.x*this.min.x),e.normal.y>0?(t+=e.normal.y*this.min.y,r+=e.normal.y*this.max.y):(t+=e.normal.y*this.max.y,r+=e.normal.y*this.min.y),e.normal.z>0?(t+=e.normal.z*this.min.z,r+=e.normal.z*this.max.z):(t+=e.normal.z*this.max.z,r+=e.normal.z*this.min.z),t<=-e.constant&&r>=-e.constant}intersectsTriangle(e){if(this.isEmpty())return!1;this.getCenter(ea),Dl.subVectors(this.max,ea),Vs.subVectors(e.a,ea),Gs.subVectors(e.b,ea),Ws.subVectors(e.c,ea),Tr.subVectors(Gs,Vs),Ar.subVectors(Ws,Gs),Qr.subVectors(Vs,Ws);let t=[0,-Tr.z,Tr.y,0,-Ar.z,Ar.y,0,-Qr.z,Qr.y,Tr.z,0,-Tr.x,Ar.z,0,-Ar.x,Qr.z,0,-Qr.x,-Tr.y,Tr.x,0,-Ar.y,Ar.x,0,-Qr.y,Qr.x,0];return!vd(t,Vs,Gs,Ws,Dl)||(t=[1,0,0,0,1,0,0,0,1],!vd(t,Vs,Gs,Ws,Dl))?!1:(Il.crossVectors(Tr,Ar),t=[Il.x,Il.y,Il.z],vd(t,Vs,Gs,Ws,Dl))}clampPoint(e,t){return t.copy(e).clamp(this.min,this.max)}distanceToPoint(e){return this.clampPoint(e,_i).distanceTo(e)}getBoundingSphere(e){return this.isEmpty()?e.makeEmpty():(this.getCenter(e.center),e.radius=this.getSize(_i).length()*.5),e}intersect(e){return this.min.max(e.min),this.max.min(e.max),this.isEmpty()&&this.makeEmpty(),this}union(e){return this.min.min(e.min),this.max.max(e.max),this}applyMatrix4(e){return this.isEmpty()?this:(Yi[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(e),Yi[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(e),Yi[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(e),Yi[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(e),Yi[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(e),Yi[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(e),Yi[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(e),Yi[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(e),this.setFromPoints(Yi),this)}translate(e){return this.min.add(e),this.max.add(e),this}equals(e){return e.min.equals(this.min)&&e.max.equals(this.max)}}const Yi=[new V,new V,new V,new V,new V,new V,new V,new V],_i=new V,Ll=new wa,Vs=new V,Gs=new V,Ws=new V,Tr=new V,Ar=new V,Qr=new V,ea=new V,Dl=new V,Il=new V,es=new V;function vd(s,e,t,r,o){for(let l=0,d=s.length-3;l<=d;l+=3){es.fromArray(s,l);const u=o.x*Math.abs(es.x)+o.y*Math.abs(es.y)+o.z*Math.abs(es.z),h=e.dot(es),g=t.dot(es),v=r.dot(es);if(Math.max(-Math.max(h,g,v),Math.min(h,g,v))>u)return!1}return!0}const qy=new wa,ta=new V,_d=new V;class Tc{constructor(e=new V,t=-1){this.isSphere=!0,this.center=e,this.radius=t}set(e,t){return this.center.copy(e),this.radius=t,this}setFromPoints(e,t){const r=this.center;t!==void 0?r.copy(t):qy.setFromPoints(e).getCenter(r);let o=0;for(let l=0,d=e.length;l<d;l++)o=Math.max(o,r.distanceToSquared(e[l]));return this.radius=Math.sqrt(o),this}copy(e){return this.center.copy(e.center),this.radius=e.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(e){return e.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(e){return e.distanceTo(this.center)-this.radius}intersectsSphere(e){const t=this.radius+e.radius;return e.center.distanceToSquared(this.center)<=t*t}intersectsBox(e){return e.intersectsSphere(this)}intersectsPlane(e){return Math.abs(e.distanceToPoint(this.center))<=this.radius}clampPoint(e,t){const r=this.center.distanceToSquared(e);return t.copy(e),r>this.radius*this.radius&&(t.sub(this.center).normalize(),t.multiplyScalar(this.radius).add(this.center)),t}getBoundingBox(e){return this.isEmpty()?(e.makeEmpty(),e):(e.set(this.center,this.center),e.expandByScalar(this.radius),e)}applyMatrix4(e){return this.center.applyMatrix4(e),this.radius=this.radius*e.getMaxScaleOnAxis(),this}translate(e){return this.center.add(e),this}expandByPoint(e){if(this.isEmpty())return this.center.copy(e),this.radius=0,this;ta.subVectors(e,this.center);const t=ta.lengthSq();if(t>this.radius*this.radius){const r=Math.sqrt(t),o=(r-this.radius)*.5;this.center.addScaledVector(ta,o/r),this.radius+=o}return this}union(e){return e.isEmpty()?this:this.isEmpty()?(this.copy(e),this):(this.center.equals(e.center)===!0?this.radius=Math.max(this.radius,e.radius):(_d.subVectors(e.center,this.center).setLength(e.radius),this.expandByPoint(ta.copy(e.center).add(_d)),this.expandByPoint(ta.copy(e.center).sub(_d))),this)}equals(e){return e.center.equals(this.center)&&e.radius===this.radius}clone(){return new this.constructor().copy(this)}}const $i=new V,yd=new V,Ul=new V,Cr=new V,Sd=new V,Ol=new V,Md=new V;class Ac{constructor(e=new V,t=new V(0,0,-1)){this.origin=e,this.direction=t}set(e,t){return this.origin.copy(e),this.direction.copy(t),this}copy(e){return this.origin.copy(e.origin),this.direction.copy(e.direction),this}at(e,t){return t.copy(this.origin).addScaledVector(this.direction,e)}lookAt(e){return this.direction.copy(e).sub(this.origin).normalize(),this}recast(e){return this.origin.copy(this.at(e,$i)),this}closestPointToPoint(e,t){t.subVectors(e,this.origin);const r=t.dot(this.direction);return r<0?t.copy(this.origin):t.copy(this.origin).addScaledVector(this.direction,r)}distanceToPoint(e){return Math.sqrt(this.distanceSqToPoint(e))}distanceSqToPoint(e){const t=$i.subVectors(e,this.origin).dot(this.direction);return t<0?this.origin.distanceToSquared(e):($i.copy(this.origin).addScaledVector(this.direction,t),$i.distanceToSquared(e))}distanceSqToSegment(e,t,r,o){yd.copy(e).add(t).multiplyScalar(.5),Ul.copy(t).sub(e).normalize(),Cr.copy(this.origin).sub(yd);const l=e.distanceTo(t)*.5,d=-this.direction.dot(Ul),u=Cr.dot(this.direction),h=-Cr.dot(Ul),g=Cr.lengthSq(),v=Math.abs(1-d*d);let _,y,M,E;if(v>0)if(_=d*h-u,y=d*u-h,E=l*v,_>=0)if(y>=-E)if(y<=E){const w=1/v;_*=w,y*=w,M=_*(_+d*y+2*u)+y*(d*_+y+2*h)+g}else y=l,_=Math.max(0,-(d*y+u)),M=-_*_+y*(y+2*h)+g;else y=-l,_=Math.max(0,-(d*y+u)),M=-_*_+y*(y+2*h)+g;else y<=-E?(_=Math.max(0,-(-d*l+u)),y=_>0?-l:Math.min(Math.max(-l,-h),l),M=-_*_+y*(y+2*h)+g):y<=E?(_=0,y=Math.min(Math.max(-l,-h),l),M=y*(y+2*h)+g):(_=Math.max(0,-(d*l+u)),y=_>0?l:Math.min(Math.max(-l,-h),l),M=-_*_+y*(y+2*h)+g);else y=d>0?-l:l,_=Math.max(0,-(d*y+u)),M=-_*_+y*(y+2*h)+g;return r&&r.copy(this.origin).addScaledVector(this.direction,_),o&&o.copy(yd).addScaledVector(Ul,y),M}intersectSphere(e,t){$i.subVectors(e.center,this.origin);const r=$i.dot(this.direction),o=$i.dot($i)-r*r,l=e.radius*e.radius;if(o>l)return null;const d=Math.sqrt(l-o),u=r-d,h=r+d;return h<0?null:u<0?this.at(h,t):this.at(u,t)}intersectsSphere(e){return this.distanceSqToPoint(e.center)<=e.radius*e.radius}distanceToPlane(e){const t=e.normal.dot(this.direction);if(t===0)return e.distanceToPoint(this.origin)===0?0:null;const r=-(this.origin.dot(e.normal)+e.constant)/t;return r>=0?r:null}intersectPlane(e,t){const r=this.distanceToPlane(e);return r===null?null:this.at(r,t)}intersectsPlane(e){const t=e.distanceToPoint(this.origin);return t===0||e.normal.dot(this.direction)*t<0}intersectBox(e,t){let r,o,l,d,u,h;const g=1/this.direction.x,v=1/this.direction.y,_=1/this.direction.z,y=this.origin;return g>=0?(r=(e.min.x-y.x)*g,o=(e.max.x-y.x)*g):(r=(e.max.x-y.x)*g,o=(e.min.x-y.x)*g),v>=0?(l=(e.min.y-y.y)*v,d=(e.max.y-y.y)*v):(l=(e.max.y-y.y)*v,d=(e.min.y-y.y)*v),r>d||l>o||((l>r||isNaN(r))&&(r=l),(d<o||isNaN(o))&&(o=d),_>=0?(u=(e.min.z-y.z)*_,h=(e.max.z-y.z)*_):(u=(e.max.z-y.z)*_,h=(e.min.z-y.z)*_),r>h||u>o)||((u>r||r!==r)&&(r=u),(h<o||o!==o)&&(o=h),o<0)?null:this.at(r>=0?r:o,t)}intersectsBox(e){return this.intersectBox(e,$i)!==null}intersectTriangle(e,t,r,o,l){Sd.subVectors(t,e),Ol.subVectors(r,e),Md.crossVectors(Sd,Ol);let d=this.direction.dot(Md),u;if(d>0){if(o)return null;u=1}else if(d<0)u=-1,d=-d;else return null;Cr.subVectors(this.origin,e);const h=u*this.direction.dot(Ol.crossVectors(Cr,Ol));if(h<0)return null;const g=u*this.direction.dot(Sd.cross(Cr));if(g<0||h+g>d)return null;const v=-u*Cr.dot(Md);return v<0?null:this.at(v/d,l)}applyMatrix4(e){return this.origin.applyMatrix4(e),this.direction.transformDirection(e),this}equals(e){return e.origin.equals(this.origin)&&e.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}}class Bt{constructor(e,t,r,o,l,d,u,h,g,v,_,y,M,E,w,S){Bt.prototype.isMatrix4=!0,this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],e!==void 0&&this.set(e,t,r,o,l,d,u,h,g,v,_,y,M,E,w,S)}set(e,t,r,o,l,d,u,h,g,v,_,y,M,E,w,S){const p=this.elements;return p[0]=e,p[4]=t,p[8]=r,p[12]=o,p[1]=l,p[5]=d,p[9]=u,p[13]=h,p[2]=g,p[6]=v,p[10]=_,p[14]=y,p[3]=M,p[7]=E,p[11]=w,p[15]=S,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new Bt().fromArray(this.elements)}copy(e){const t=this.elements,r=e.elements;return t[0]=r[0],t[1]=r[1],t[2]=r[2],t[3]=r[3],t[4]=r[4],t[5]=r[5],t[6]=r[6],t[7]=r[7],t[8]=r[8],t[9]=r[9],t[10]=r[10],t[11]=r[11],t[12]=r[12],t[13]=r[13],t[14]=r[14],t[15]=r[15],this}copyPosition(e){const t=this.elements,r=e.elements;return t[12]=r[12],t[13]=r[13],t[14]=r[14],this}setFromMatrix3(e){const t=e.elements;return this.set(t[0],t[3],t[6],0,t[1],t[4],t[7],0,t[2],t[5],t[8],0,0,0,0,1),this}extractBasis(e,t,r){return e.setFromMatrixColumn(this,0),t.setFromMatrixColumn(this,1),r.setFromMatrixColumn(this,2),this}makeBasis(e,t,r){return this.set(e.x,t.x,r.x,0,e.y,t.y,r.y,0,e.z,t.z,r.z,0,0,0,0,1),this}extractRotation(e){const t=this.elements,r=e.elements,o=1/Xs.setFromMatrixColumn(e,0).length(),l=1/Xs.setFromMatrixColumn(e,1).length(),d=1/Xs.setFromMatrixColumn(e,2).length();return t[0]=r[0]*o,t[1]=r[1]*o,t[2]=r[2]*o,t[3]=0,t[4]=r[4]*l,t[5]=r[5]*l,t[6]=r[6]*l,t[7]=0,t[8]=r[8]*d,t[9]=r[9]*d,t[10]=r[10]*d,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromEuler(e){const t=this.elements,r=e.x,o=e.y,l=e.z,d=Math.cos(r),u=Math.sin(r),h=Math.cos(o),g=Math.sin(o),v=Math.cos(l),_=Math.sin(l);if(e.order==="XYZ"){const y=d*v,M=d*_,E=u*v,w=u*_;t[0]=h*v,t[4]=-h*_,t[8]=g,t[1]=M+E*g,t[5]=y-w*g,t[9]=-u*h,t[2]=w-y*g,t[6]=E+M*g,t[10]=d*h}else if(e.order==="YXZ"){const y=h*v,M=h*_,E=g*v,w=g*_;t[0]=y+w*u,t[4]=E*u-M,t[8]=d*g,t[1]=d*_,t[5]=d*v,t[9]=-u,t[2]=M*u-E,t[6]=w+y*u,t[10]=d*h}else if(e.order==="ZXY"){const y=h*v,M=h*_,E=g*v,w=g*_;t[0]=y-w*u,t[4]=-d*_,t[8]=E+M*u,t[1]=M+E*u,t[5]=d*v,t[9]=w-y*u,t[2]=-d*g,t[6]=u,t[10]=d*h}else if(e.order==="ZYX"){const y=d*v,M=d*_,E=u*v,w=u*_;t[0]=h*v,t[4]=E*g-M,t[8]=y*g+w,t[1]=h*_,t[5]=w*g+y,t[9]=M*g-E,t[2]=-g,t[6]=u*h,t[10]=d*h}else if(e.order==="YZX"){const y=d*h,M=d*g,E=u*h,w=u*g;t[0]=h*v,t[4]=w-y*_,t[8]=E*_+M,t[1]=_,t[5]=d*v,t[9]=-u*v,t[2]=-g*v,t[6]=M*_+E,t[10]=y-w*_}else if(e.order==="XZY"){const y=d*h,M=d*g,E=u*h,w=u*g;t[0]=h*v,t[4]=-_,t[8]=g*v,t[1]=y*_+w,t[5]=d*v,t[9]=M*_-E,t[2]=E*_-M,t[6]=u*v,t[10]=w*_+y}return t[3]=0,t[7]=0,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromQuaternion(e){return this.compose(Ky,e,Zy)}lookAt(e,t,r){const o=this.elements;return qn.subVectors(e,t),qn.lengthSq()===0&&(qn.z=1),qn.normalize(),Rr.crossVectors(r,qn),Rr.lengthSq()===0&&(Math.abs(r.z)===1?qn.x+=1e-4:qn.z+=1e-4,qn.normalize(),Rr.crossVectors(r,qn)),Rr.normalize(),kl.crossVectors(qn,Rr),o[0]=Rr.x,o[4]=kl.x,o[8]=qn.x,o[1]=Rr.y,o[5]=kl.y,o[9]=qn.y,o[2]=Rr.z,o[6]=kl.z,o[10]=qn.z,this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){const r=e.elements,o=t.elements,l=this.elements,d=r[0],u=r[4],h=r[8],g=r[12],v=r[1],_=r[5],y=r[9],M=r[13],E=r[2],w=r[6],S=r[10],p=r[14],N=r[3],C=r[7],T=r[11],B=r[15],O=o[0],I=o[4],U=o[8],P=o[12],b=o[1],z=o[5],ee=o[9],q=o[13],le=o[2],he=o[6],se=o[10],ue=o[14],j=o[3],de=o[7],oe=o[11],F=o[15];return l[0]=d*O+u*b+h*le+g*j,l[4]=d*I+u*z+h*he+g*de,l[8]=d*U+u*ee+h*se+g*oe,l[12]=d*P+u*q+h*ue+g*F,l[1]=v*O+_*b+y*le+M*j,l[5]=v*I+_*z+y*he+M*de,l[9]=v*U+_*ee+y*se+M*oe,l[13]=v*P+_*q+y*ue+M*F,l[2]=E*O+w*b+S*le+p*j,l[6]=E*I+w*z+S*he+p*de,l[10]=E*U+w*ee+S*se+p*oe,l[14]=E*P+w*q+S*ue+p*F,l[3]=N*O+C*b+T*le+B*j,l[7]=N*I+C*z+T*he+B*de,l[11]=N*U+C*ee+T*se+B*oe,l[15]=N*P+C*q+T*ue+B*F,this}multiplyScalar(e){const t=this.elements;return t[0]*=e,t[4]*=e,t[8]*=e,t[12]*=e,t[1]*=e,t[5]*=e,t[9]*=e,t[13]*=e,t[2]*=e,t[6]*=e,t[10]*=e,t[14]*=e,t[3]*=e,t[7]*=e,t[11]*=e,t[15]*=e,this}determinant(){const e=this.elements,t=e[0],r=e[4],o=e[8],l=e[12],d=e[1],u=e[5],h=e[9],g=e[13],v=e[2],_=e[6],y=e[10],M=e[14],E=e[3],w=e[7],S=e[11],p=e[15];return E*(+l*h*_-o*g*_-l*u*y+r*g*y+o*u*M-r*h*M)+w*(+t*h*M-t*g*y+l*d*y-o*d*M+o*g*v-l*h*v)+S*(+t*g*_-t*u*M-l*d*_+r*d*M+l*u*v-r*g*v)+p*(-o*u*v-t*h*_+t*u*y+o*d*_-r*d*y+r*h*v)}transpose(){const e=this.elements;let t;return t=e[1],e[1]=e[4],e[4]=t,t=e[2],e[2]=e[8],e[8]=t,t=e[6],e[6]=e[9],e[9]=t,t=e[3],e[3]=e[12],e[12]=t,t=e[7],e[7]=e[13],e[13]=t,t=e[11],e[11]=e[14],e[14]=t,this}setPosition(e,t,r){const o=this.elements;return e.isVector3?(o[12]=e.x,o[13]=e.y,o[14]=e.z):(o[12]=e,o[13]=t,o[14]=r),this}invert(){const e=this.elements,t=e[0],r=e[1],o=e[2],l=e[3],d=e[4],u=e[5],h=e[6],g=e[7],v=e[8],_=e[9],y=e[10],M=e[11],E=e[12],w=e[13],S=e[14],p=e[15],N=_*S*g-w*y*g+w*h*M-u*S*M-_*h*p+u*y*p,C=E*y*g-v*S*g-E*h*M+d*S*M+v*h*p-d*y*p,T=v*w*g-E*_*g+E*u*M-d*w*M-v*u*p+d*_*p,B=E*_*h-v*w*h-E*u*y+d*w*y+v*u*S-d*_*S,O=t*N+r*C+o*T+l*B;if(O===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);const I=1/O;return e[0]=N*I,e[1]=(w*y*l-_*S*l-w*o*M+r*S*M+_*o*p-r*y*p)*I,e[2]=(u*S*l-w*h*l+w*o*g-r*S*g-u*o*p+r*h*p)*I,e[3]=(_*h*l-u*y*l-_*o*g+r*y*g+u*o*M-r*h*M)*I,e[4]=C*I,e[5]=(v*S*l-E*y*l+E*o*M-t*S*M-v*o*p+t*y*p)*I,e[6]=(E*h*l-d*S*l-E*o*g+t*S*g+d*o*p-t*h*p)*I,e[7]=(d*y*l-v*h*l+v*o*g-t*y*g-d*o*M+t*h*M)*I,e[8]=T*I,e[9]=(E*_*l-v*w*l-E*r*M+t*w*M+v*r*p-t*_*p)*I,e[10]=(d*w*l-E*u*l+E*r*g-t*w*g-d*r*p+t*u*p)*I,e[11]=(v*u*l-d*_*l-v*r*g+t*_*g+d*r*M-t*u*M)*I,e[12]=B*I,e[13]=(v*w*o-E*_*o+E*r*y-t*w*y-v*r*S+t*_*S)*I,e[14]=(E*u*o-d*w*o-E*r*h+t*w*h+d*r*S-t*u*S)*I,e[15]=(d*_*o-v*u*o+v*r*h-t*_*h-d*r*y+t*u*y)*I,this}scale(e){const t=this.elements,r=e.x,o=e.y,l=e.z;return t[0]*=r,t[4]*=o,t[8]*=l,t[1]*=r,t[5]*=o,t[9]*=l,t[2]*=r,t[6]*=o,t[10]*=l,t[3]*=r,t[7]*=o,t[11]*=l,this}getMaxScaleOnAxis(){const e=this.elements,t=e[0]*e[0]+e[1]*e[1]+e[2]*e[2],r=e[4]*e[4]+e[5]*e[5]+e[6]*e[6],o=e[8]*e[8]+e[9]*e[9]+e[10]*e[10];return Math.sqrt(Math.max(t,r,o))}makeTranslation(e,t,r){return e.isVector3?this.set(1,0,0,e.x,0,1,0,e.y,0,0,1,e.z,0,0,0,1):this.set(1,0,0,e,0,1,0,t,0,0,1,r,0,0,0,1),this}makeRotationX(e){const t=Math.cos(e),r=Math.sin(e);return this.set(1,0,0,0,0,t,-r,0,0,r,t,0,0,0,0,1),this}makeRotationY(e){const t=Math.cos(e),r=Math.sin(e);return this.set(t,0,r,0,0,1,0,0,-r,0,t,0,0,0,0,1),this}makeRotationZ(e){const t=Math.cos(e),r=Math.sin(e);return this.set(t,-r,0,0,r,t,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(e,t){const r=Math.cos(t),o=Math.sin(t),l=1-r,d=e.x,u=e.y,h=e.z,g=l*d,v=l*u;return this.set(g*d+r,g*u-o*h,g*h+o*u,0,g*u+o*h,v*u+r,v*h-o*d,0,g*h-o*u,v*h+o*d,l*h*h+r,0,0,0,0,1),this}makeScale(e,t,r){return this.set(e,0,0,0,0,t,0,0,0,0,r,0,0,0,0,1),this}makeShear(e,t,r,o,l,d){return this.set(1,r,l,0,e,1,d,0,t,o,1,0,0,0,0,1),this}compose(e,t,r){const o=this.elements,l=t._x,d=t._y,u=t._z,h=t._w,g=l+l,v=d+d,_=u+u,y=l*g,M=l*v,E=l*_,w=d*v,S=d*_,p=u*_,N=h*g,C=h*v,T=h*_,B=r.x,O=r.y,I=r.z;return o[0]=(1-(w+p))*B,o[1]=(M+T)*B,o[2]=(E-C)*B,o[3]=0,o[4]=(M-T)*O,o[5]=(1-(y+p))*O,o[6]=(S+N)*O,o[7]=0,o[8]=(E+C)*I,o[9]=(S-N)*I,o[10]=(1-(y+w))*I,o[11]=0,o[12]=e.x,o[13]=e.y,o[14]=e.z,o[15]=1,this}decompose(e,t,r){const o=this.elements;let l=Xs.set(o[0],o[1],o[2]).length();const d=Xs.set(o[4],o[5],o[6]).length(),u=Xs.set(o[8],o[9],o[10]).length();this.determinant()<0&&(l=-l),e.x=o[12],e.y=o[13],e.z=o[14],yi.copy(this);const g=1/l,v=1/d,_=1/u;return yi.elements[0]*=g,yi.elements[1]*=g,yi.elements[2]*=g,yi.elements[4]*=v,yi.elements[5]*=v,yi.elements[6]*=v,yi.elements[8]*=_,yi.elements[9]*=_,yi.elements[10]*=_,t.setFromRotationMatrix(yi),r.x=l,r.y=d,r.z=u,this}makePerspective(e,t,r,o,l,d,u=tr){const h=this.elements,g=2*l/(t-e),v=2*l/(r-o),_=(t+e)/(t-e),y=(r+o)/(r-o);let M,E;if(u===tr)M=-(d+l)/(d-l),E=-2*d*l/(d-l);else if(u===xc)M=-d/(d-l),E=-d*l/(d-l);else throw new Error("THREE.Matrix4.makePerspective(): Invalid coordinate system: "+u);return h[0]=g,h[4]=0,h[8]=_,h[12]=0,h[1]=0,h[5]=v,h[9]=y,h[13]=0,h[2]=0,h[6]=0,h[10]=M,h[14]=E,h[3]=0,h[7]=0,h[11]=-1,h[15]=0,this}makeOrthographic(e,t,r,o,l,d,u=tr){const h=this.elements,g=1/(t-e),v=1/(r-o),_=1/(d-l),y=(t+e)*g,M=(r+o)*v;let E,w;if(u===tr)E=(d+l)*_,w=-2*_;else if(u===xc)E=l*_,w=-1*_;else throw new Error("THREE.Matrix4.makeOrthographic(): Invalid coordinate system: "+u);return h[0]=2*g,h[4]=0,h[8]=0,h[12]=-y,h[1]=0,h[5]=2*v,h[9]=0,h[13]=-M,h[2]=0,h[6]=0,h[10]=w,h[14]=-E,h[3]=0,h[7]=0,h[11]=0,h[15]=1,this}equals(e){const t=this.elements,r=e.elements;for(let o=0;o<16;o++)if(t[o]!==r[o])return!1;return!0}fromArray(e,t=0){for(let r=0;r<16;r++)this.elements[r]=e[r+t];return this}toArray(e=[],t=0){const r=this.elements;return e[t]=r[0],e[t+1]=r[1],e[t+2]=r[2],e[t+3]=r[3],e[t+4]=r[4],e[t+5]=r[5],e[t+6]=r[6],e[t+7]=r[7],e[t+8]=r[8],e[t+9]=r[9],e[t+10]=r[10],e[t+11]=r[11],e[t+12]=r[12],e[t+13]=r[13],e[t+14]=r[14],e[t+15]=r[15],e}}const Xs=new V,yi=new Bt,Ky=new V(0,0,0),Zy=new V(1,1,1),Rr=new V,kl=new V,qn=new V,i0=new Bt,r0=new hs;class Ii{constructor(e=0,t=0,r=0,o=Ii.DEFAULT_ORDER){this.isEuler=!0,this._x=e,this._y=t,this._z=r,this._order=o}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get order(){return this._order}set order(e){this._order=e,this._onChangeCallback()}set(e,t,r,o=this._order){return this._x=e,this._y=t,this._z=r,this._order=o,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(e){return this._x=e._x,this._y=e._y,this._z=e._z,this._order=e._order,this._onChangeCallback(),this}setFromRotationMatrix(e,t=this._order,r=!0){const o=e.elements,l=o[0],d=o[4],u=o[8],h=o[1],g=o[5],v=o[9],_=o[2],y=o[6],M=o[10];switch(t){case"XYZ":this._y=Math.asin(vn(u,-1,1)),Math.abs(u)<.9999999?(this._x=Math.atan2(-v,M),this._z=Math.atan2(-d,l)):(this._x=Math.atan2(y,g),this._z=0);break;case"YXZ":this._x=Math.asin(-vn(v,-1,1)),Math.abs(v)<.9999999?(this._y=Math.atan2(u,M),this._z=Math.atan2(h,g)):(this._y=Math.atan2(-_,l),this._z=0);break;case"ZXY":this._x=Math.asin(vn(y,-1,1)),Math.abs(y)<.9999999?(this._y=Math.atan2(-_,M),this._z=Math.atan2(-d,g)):(this._y=0,this._z=Math.atan2(h,l));break;case"ZYX":this._y=Math.asin(-vn(_,-1,1)),Math.abs(_)<.9999999?(this._x=Math.atan2(y,M),this._z=Math.atan2(h,l)):(this._x=0,this._z=Math.atan2(-d,g));break;case"YZX":this._z=Math.asin(vn(h,-1,1)),Math.abs(h)<.9999999?(this._x=Math.atan2(-v,g),this._y=Math.atan2(-_,l)):(this._x=0,this._y=Math.atan2(u,M));break;case"XZY":this._z=Math.asin(-vn(d,-1,1)),Math.abs(d)<.9999999?(this._x=Math.atan2(y,g),this._y=Math.atan2(u,l)):(this._x=Math.atan2(-v,M),this._y=0);break;default:console.warn("THREE.Euler: .setFromRotationMatrix() encountered an unknown order: "+t)}return this._order=t,r===!0&&this._onChangeCallback(),this}setFromQuaternion(e,t,r){return i0.makeRotationFromQuaternion(e),this.setFromRotationMatrix(i0,t,r)}setFromVector3(e,t=this._order){return this.set(e.x,e.y,e.z,t)}reorder(e){return r0.setFromEuler(this),this.setFromQuaternion(r0,e)}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._order===this._order}fromArray(e){return this._x=e[0],this._y=e[1],this._z=e[2],e[3]!==void 0&&(this._order=e[3]),this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._order,e}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}}Ii.DEFAULT_ORDER="XYZ";class ef{constructor(){this.mask=1}set(e){this.mask=(1<<e|0)>>>0}enable(e){this.mask|=1<<e|0}enableAll(){this.mask=-1}toggle(e){this.mask^=1<<e|0}disable(e){this.mask&=~(1<<e|0)}disableAll(){this.mask=0}test(e){return(this.mask&e.mask)!==0}isEnabled(e){return(this.mask&(1<<e|0))!==0}}let Jy=0;const s0=new V,Ys=new hs,qi=new Bt,Fl=new V,na=new V,Qy=new V,e1=new hs,o0=new V(1,0,0),a0=new V(0,1,0),l0=new V(0,0,1),c0={type:"added"},t1={type:"removed"},$s={type:"childadded",child:null},Ed={type:"childremoved",child:null};class cn extends ms{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:Jy++}),this.uuid=nr(),this.name="",this.type="Object3D",this.parent=null,this.children=[],this.up=cn.DEFAULT_UP.clone();const e=new V,t=new Ii,r=new hs,o=new V(1,1,1);function l(){r.setFromEuler(t,!1)}function d(){t.setFromQuaternion(r,void 0,!1)}t._onChange(l),r._onChange(d),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:e},rotation:{configurable:!0,enumerable:!0,value:t},quaternion:{configurable:!0,enumerable:!0,value:r},scale:{configurable:!0,enumerable:!0,value:o},modelViewMatrix:{value:new Bt},normalMatrix:{value:new ft}}),this.matrix=new Bt,this.matrixWorld=new Bt,this.matrixAutoUpdate=cn.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=cn.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new ef,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.userData={}}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(e){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(e),this.matrix.decompose(this.position,this.quaternion,this.scale)}applyQuaternion(e){return this.quaternion.premultiply(e),this}setRotationFromAxisAngle(e,t){this.quaternion.setFromAxisAngle(e,t)}setRotationFromEuler(e){this.quaternion.setFromEuler(e,!0)}setRotationFromMatrix(e){this.quaternion.setFromRotationMatrix(e)}setRotationFromQuaternion(e){this.quaternion.copy(e)}rotateOnAxis(e,t){return Ys.setFromAxisAngle(e,t),this.quaternion.multiply(Ys),this}rotateOnWorldAxis(e,t){return Ys.setFromAxisAngle(e,t),this.quaternion.premultiply(Ys),this}rotateX(e){return this.rotateOnAxis(o0,e)}rotateY(e){return this.rotateOnAxis(a0,e)}rotateZ(e){return this.rotateOnAxis(l0,e)}translateOnAxis(e,t){return s0.copy(e).applyQuaternion(this.quaternion),this.position.add(s0.multiplyScalar(t)),this}translateX(e){return this.translateOnAxis(o0,e)}translateY(e){return this.translateOnAxis(a0,e)}translateZ(e){return this.translateOnAxis(l0,e)}localToWorld(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4(this.matrixWorld)}worldToLocal(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4(qi.copy(this.matrixWorld).invert())}lookAt(e,t,r){e.isVector3?Fl.copy(e):Fl.set(e,t,r);const o=this.parent;this.updateWorldMatrix(!0,!1),na.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?qi.lookAt(na,Fl,this.up):qi.lookAt(Fl,na,this.up),this.quaternion.setFromRotationMatrix(qi),o&&(qi.extractRotation(o.matrixWorld),Ys.setFromRotationMatrix(qi),this.quaternion.premultiply(Ys.invert()))}add(e){if(arguments.length>1){for(let t=0;t<arguments.length;t++)this.add(arguments[t]);return this}return e===this?(console.error("THREE.Object3D.add: object can't be added as a child of itself.",e),this):(e&&e.isObject3D?(e.removeFromParent(),e.parent=this,this.children.push(e),e.dispatchEvent(c0),$s.child=e,this.dispatchEvent($s),$s.child=null):console.error("THREE.Object3D.add: object not an instance of THREE.Object3D.",e),this)}remove(e){if(arguments.length>1){for(let r=0;r<arguments.length;r++)this.remove(arguments[r]);return this}const t=this.children.indexOf(e);return t!==-1&&(e.parent=null,this.children.splice(t,1),e.dispatchEvent(t1),Ed.child=e,this.dispatchEvent(Ed),Ed.child=null),this}removeFromParent(){const e=this.parent;return e!==null&&e.remove(this),this}clear(){return this.remove(...this.children)}attach(e){return this.updateWorldMatrix(!0,!1),qi.copy(this.matrixWorld).invert(),e.parent!==null&&(e.parent.updateWorldMatrix(!0,!1),qi.multiply(e.parent.matrixWorld)),e.applyMatrix4(qi),e.removeFromParent(),e.parent=this,this.children.push(e),e.updateWorldMatrix(!1,!0),e.dispatchEvent(c0),$s.child=e,this.dispatchEvent($s),$s.child=null,this}getObjectById(e){return this.getObjectByProperty("id",e)}getObjectByName(e){return this.getObjectByProperty("name",e)}getObjectByProperty(e,t){if(this[e]===t)return this;for(let r=0,o=this.children.length;r<o;r++){const d=this.children[r].getObjectByProperty(e,t);if(d!==void 0)return d}}getObjectsByProperty(e,t,r=[]){this[e]===t&&r.push(this);const o=this.children;for(let l=0,d=o.length;l<d;l++)o[l].getObjectsByProperty(e,t,r);return r}getWorldPosition(e){return this.updateWorldMatrix(!0,!1),e.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(na,e,Qy),e}getWorldScale(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(na,e1,e),e}getWorldDirection(e){this.updateWorldMatrix(!0,!1);const t=this.matrixWorld.elements;return e.set(t[8],t[9],t[10]).normalize()}raycast(){}traverse(e){e(this);const t=this.children;for(let r=0,o=t.length;r<o;r++)t[r].traverse(e)}traverseVisible(e){if(this.visible===!1)return;e(this);const t=this.children;for(let r=0,o=t.length;r<o;r++)t[r].traverseVisible(e)}traverseAncestors(e){const t=this.parent;t!==null&&(e(t),t.traverseAncestors(e))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale),this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(e){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||e)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,e=!0);const t=this.children;for(let r=0,o=t.length;r<o;r++)t[r].updateMatrixWorld(e)}updateWorldMatrix(e,t){const r=this.parent;if(e===!0&&r!==null&&r.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),t===!0){const o=this.children;for(let l=0,d=o.length;l<d;l++)o[l].updateWorldMatrix(!1,!0)}}toJSON(e){const t=e===void 0||typeof e=="string",r={};t&&(e={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},r.metadata={version:4.6,type:"Object",generator:"Object3D.toJSON"});const o={};o.uuid=this.uuid,o.type=this.type,this.name!==""&&(o.name=this.name),this.castShadow===!0&&(o.castShadow=!0),this.receiveShadow===!0&&(o.receiveShadow=!0),this.visible===!1&&(o.visible=!1),this.frustumCulled===!1&&(o.frustumCulled=!1),this.renderOrder!==0&&(o.renderOrder=this.renderOrder),Object.keys(this.userData).length>0&&(o.userData=this.userData),o.layers=this.layers.mask,o.matrix=this.matrix.toArray(),o.up=this.up.toArray(),this.matrixAutoUpdate===!1&&(o.matrixAutoUpdate=!1),this.isInstancedMesh&&(o.type="InstancedMesh",o.count=this.count,o.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(o.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(o.type="BatchedMesh",o.perObjectFrustumCulled=this.perObjectFrustumCulled,o.sortObjects=this.sortObjects,o.drawRanges=this._drawRanges,o.reservedRanges=this._reservedRanges,o.visibility=this._visibility,o.active=this._active,o.bounds=this._bounds.map(u=>({boxInitialized:u.boxInitialized,boxMin:u.box.min.toArray(),boxMax:u.box.max.toArray(),sphereInitialized:u.sphereInitialized,sphereRadius:u.sphere.radius,sphereCenter:u.sphere.center.toArray()})),o.maxInstanceCount=this._maxInstanceCount,o.maxVertexCount=this._maxVertexCount,o.maxIndexCount=this._maxIndexCount,o.geometryInitialized=this._geometryInitialized,o.geometryCount=this._geometryCount,o.matricesTexture=this._matricesTexture.toJSON(e),this._colorsTexture!==null&&(o.colorsTexture=this._colorsTexture.toJSON(e)),this.boundingSphere!==null&&(o.boundingSphere={center:o.boundingSphere.center.toArray(),radius:o.boundingSphere.radius}),this.boundingBox!==null&&(o.boundingBox={min:o.boundingBox.min.toArray(),max:o.boundingBox.max.toArray()}));function l(u,h){return u[h.uuid]===void 0&&(u[h.uuid]=h.toJSON(e)),h.uuid}if(this.isScene)this.background&&(this.background.isColor?o.background=this.background.toJSON():this.background.isTexture&&(o.background=this.background.toJSON(e).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(o.environment=this.environment.toJSON(e).uuid);else if(this.isMesh||this.isLine||this.isPoints){o.geometry=l(e.geometries,this.geometry);const u=this.geometry.parameters;if(u!==void 0&&u.shapes!==void 0){const h=u.shapes;if(Array.isArray(h))for(let g=0,v=h.length;g<v;g++){const _=h[g];l(e.shapes,_)}else l(e.shapes,h)}}if(this.isSkinnedMesh&&(o.bindMode=this.bindMode,o.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(l(e.skeletons,this.skeleton),o.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){const u=[];for(let h=0,g=this.material.length;h<g;h++)u.push(l(e.materials,this.material[h]));o.material=u}else o.material=l(e.materials,this.material);if(this.children.length>0){o.children=[];for(let u=0;u<this.children.length;u++)o.children.push(this.children[u].toJSON(e).object)}if(this.animations.length>0){o.animations=[];for(let u=0;u<this.animations.length;u++){const h=this.animations[u];o.animations.push(l(e.animations,h))}}if(t){const u=d(e.geometries),h=d(e.materials),g=d(e.textures),v=d(e.images),_=d(e.shapes),y=d(e.skeletons),M=d(e.animations),E=d(e.nodes);u.length>0&&(r.geometries=u),h.length>0&&(r.materials=h),g.length>0&&(r.textures=g),v.length>0&&(r.images=v),_.length>0&&(r.shapes=_),y.length>0&&(r.skeletons=y),M.length>0&&(r.animations=M),E.length>0&&(r.nodes=E)}return r.object=o,r;function d(u){const h=[];for(const g in u){const v=u[g];delete v.metadata,h.push(v)}return h}}clone(e){return new this.constructor().copy(this,e)}copy(e,t=!0){if(this.name=e.name,this.up.copy(e.up),this.position.copy(e.position),this.rotation.order=e.rotation.order,this.quaternion.copy(e.quaternion),this.scale.copy(e.scale),this.matrix.copy(e.matrix),this.matrixWorld.copy(e.matrixWorld),this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrixWorldAutoUpdate=e.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=e.matrixWorldNeedsUpdate,this.layers.mask=e.layers.mask,this.visible=e.visible,this.castShadow=e.castShadow,this.receiveShadow=e.receiveShadow,this.frustumCulled=e.frustumCulled,this.renderOrder=e.renderOrder,this.animations=e.animations.slice(),this.userData=JSON.parse(JSON.stringify(e.userData)),t===!0)for(let r=0;r<e.children.length;r++){const o=e.children[r];this.add(o.clone())}return this}}cn.DEFAULT_UP=new V(0,1,0);cn.DEFAULT_MATRIX_AUTO_UPDATE=!0;cn.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;const Si=new V,Ki=new V,wd=new V,Zi=new V,qs=new V,Ks=new V,u0=new V,bd=new V,Td=new V,Ad=new V,Cd=new Jt,Rd=new Jt,Nd=new Jt;class ci{constructor(e=new V,t=new V,r=new V){this.a=e,this.b=t,this.c=r}static getNormal(e,t,r,o){o.subVectors(r,t),Si.subVectors(e,t),o.cross(Si);const l=o.lengthSq();return l>0?o.multiplyScalar(1/Math.sqrt(l)):o.set(0,0,0)}static getBarycoord(e,t,r,o,l){Si.subVectors(o,t),Ki.subVectors(r,t),wd.subVectors(e,t);const d=Si.dot(Si),u=Si.dot(Ki),h=Si.dot(wd),g=Ki.dot(Ki),v=Ki.dot(wd),_=d*g-u*u;if(_===0)return l.set(0,0,0),null;const y=1/_,M=(g*h-u*v)*y,E=(d*v-u*h)*y;return l.set(1-M-E,E,M)}static containsPoint(e,t,r,o){return this.getBarycoord(e,t,r,o,Zi)===null?!1:Zi.x>=0&&Zi.y>=0&&Zi.x+Zi.y<=1}static getInterpolation(e,t,r,o,l,d,u,h){return this.getBarycoord(e,t,r,o,Zi)===null?(h.x=0,h.y=0,"z"in h&&(h.z=0),"w"in h&&(h.w=0),null):(h.setScalar(0),h.addScaledVector(l,Zi.x),h.addScaledVector(d,Zi.y),h.addScaledVector(u,Zi.z),h)}static getInterpolatedAttribute(e,t,r,o,l,d){return Cd.setScalar(0),Rd.setScalar(0),Nd.setScalar(0),Cd.fromBufferAttribute(e,t),Rd.fromBufferAttribute(e,r),Nd.fromBufferAttribute(e,o),d.setScalar(0),d.addScaledVector(Cd,l.x),d.addScaledVector(Rd,l.y),d.addScaledVector(Nd,l.z),d}static isFrontFacing(e,t,r,o){return Si.subVectors(r,t),Ki.subVectors(e,t),Si.cross(Ki).dot(o)<0}set(e,t,r){return this.a.copy(e),this.b.copy(t),this.c.copy(r),this}setFromPointsAndIndices(e,t,r,o){return this.a.copy(e[t]),this.b.copy(e[r]),this.c.copy(e[o]),this}setFromAttributeAndIndices(e,t,r,o){return this.a.fromBufferAttribute(e,t),this.b.fromBufferAttribute(e,r),this.c.fromBufferAttribute(e,o),this}clone(){return new this.constructor().copy(this)}copy(e){return this.a.copy(e.a),this.b.copy(e.b),this.c.copy(e.c),this}getArea(){return Si.subVectors(this.c,this.b),Ki.subVectors(this.a,this.b),Si.cross(Ki).length()*.5}getMidpoint(e){return e.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(e){return ci.getNormal(this.a,this.b,this.c,e)}getPlane(e){return e.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(e,t){return ci.getBarycoord(e,this.a,this.b,this.c,t)}getInterpolation(e,t,r,o,l){return ci.getInterpolation(e,this.a,this.b,this.c,t,r,o,l)}containsPoint(e){return ci.containsPoint(e,this.a,this.b,this.c)}isFrontFacing(e){return ci.isFrontFacing(this.a,this.b,this.c,e)}intersectsBox(e){return e.intersectsTriangle(this)}closestPointToPoint(e,t){const r=this.a,o=this.b,l=this.c;let d,u;qs.subVectors(o,r),Ks.subVectors(l,r),bd.subVectors(e,r);const h=qs.dot(bd),g=Ks.dot(bd);if(h<=0&&g<=0)return t.copy(r);Td.subVectors(e,o);const v=qs.dot(Td),_=Ks.dot(Td);if(v>=0&&_<=v)return t.copy(o);const y=h*_-v*g;if(y<=0&&h>=0&&v<=0)return d=h/(h-v),t.copy(r).addScaledVector(qs,d);Ad.subVectors(e,l);const M=qs.dot(Ad),E=Ks.dot(Ad);if(E>=0&&M<=E)return t.copy(l);const w=M*g-h*E;if(w<=0&&g>=0&&E<=0)return u=g/(g-E),t.copy(r).addScaledVector(Ks,u);const S=v*E-M*_;if(S<=0&&_-v>=0&&M-E>=0)return u0.subVectors(l,o),u=(_-v)/(_-v+(M-E)),t.copy(o).addScaledVector(u0,u);const p=1/(S+w+y);return d=w*p,u=y*p,t.copy(r).addScaledVector(qs,d).addScaledVector(Ks,u)}equals(e){return e.a.equals(this.a)&&e.b.equals(this.b)&&e.c.equals(this.c)}}const Hg={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},Nr={h:0,s:0,l:0},zl={h:0,s:0,l:0};function Pd(s,e,t){return t<0&&(t+=1),t>1&&(t-=1),t<1/6?s+(e-s)*6*t:t<1/2?e:t<2/3?s+(e-s)*6*(2/3-t):s}class _t{constructor(e,t,r){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(e,t,r)}set(e,t,r){if(t===void 0&&r===void 0){const o=e;o&&o.isColor?this.copy(o):typeof o=="number"?this.setHex(o):typeof o=="string"&&this.setStyle(o)}else this.setRGB(e,t,r);return this}setScalar(e){return this.r=e,this.g=e,this.b=e,this}setHex(e,t=ai){return e=Math.floor(e),this.r=(e>>16&255)/255,this.g=(e>>8&255)/255,this.b=(e&255)/255,At.toWorkingColorSpace(this,t),this}setRGB(e,t,r,o=At.workingColorSpace){return this.r=e,this.g=t,this.b=r,At.toWorkingColorSpace(this,o),this}setHSL(e,t,r,o=At.workingColorSpace){if(e=Fy(e,1),t=vn(t,0,1),r=vn(r,0,1),t===0)this.r=this.g=this.b=r;else{const l=r<=.5?r*(1+t):r+t-r*t,d=2*r-l;this.r=Pd(d,l,e+1/3),this.g=Pd(d,l,e),this.b=Pd(d,l,e-1/3)}return At.toWorkingColorSpace(this,o),this}setStyle(e,t=ai){function r(l){l!==void 0&&parseFloat(l)<1&&console.warn("THREE.Color: Alpha component of "+e+" will be ignored.")}let o;if(o=/^(\w+)\(([^\)]*)\)/.exec(e)){let l;const d=o[1],u=o[2];switch(d){case"rgb":case"rgba":if(l=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(u))return r(l[4]),this.setRGB(Math.min(255,parseInt(l[1],10))/255,Math.min(255,parseInt(l[2],10))/255,Math.min(255,parseInt(l[3],10))/255,t);if(l=/^\s*(\d+)\%\s*,\s*(\d+)\%\s*,\s*(\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(u))return r(l[4]),this.setRGB(Math.min(100,parseInt(l[1],10))/100,Math.min(100,parseInt(l[2],10))/100,Math.min(100,parseInt(l[3],10))/100,t);break;case"hsl":case"hsla":if(l=/^\s*(\d*\.?\d+)\s*,\s*(\d*\.?\d+)\%\s*,\s*(\d*\.?\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(u))return r(l[4]),this.setHSL(parseFloat(l[1])/360,parseFloat(l[2])/100,parseFloat(l[3])/100,t);break;default:console.warn("THREE.Color: Unknown color model "+e)}}else if(o=/^\#([A-Fa-f\d]+)$/.exec(e)){const l=o[1],d=l.length;if(d===3)return this.setRGB(parseInt(l.charAt(0),16)/15,parseInt(l.charAt(1),16)/15,parseInt(l.charAt(2),16)/15,t);if(d===6)return this.setHex(parseInt(l,16),t);console.warn("THREE.Color: Invalid hex color "+e)}else if(e&&e.length>0)return this.setColorName(e,t);return this}setColorName(e,t=ai){const r=Hg[e.toLowerCase()];return r!==void 0?this.setHex(r,t):console.warn("THREE.Color: Unknown color "+e),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(e){return this.r=e.r,this.g=e.g,this.b=e.b,this}copySRGBToLinear(e){return this.r=ir(e.r),this.g=ir(e.g),this.b=ir(e.b),this}copyLinearToSRGB(e){return this.r=ho(e.r),this.g=ho(e.g),this.b=ho(e.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(e=ai){return At.fromWorkingColorSpace(Tn.copy(this),e),Math.round(vn(Tn.r*255,0,255))*65536+Math.round(vn(Tn.g*255,0,255))*256+Math.round(vn(Tn.b*255,0,255))}getHexString(e=ai){return("000000"+this.getHex(e).toString(16)).slice(-6)}getHSL(e,t=At.workingColorSpace){At.fromWorkingColorSpace(Tn.copy(this),t);const r=Tn.r,o=Tn.g,l=Tn.b,d=Math.max(r,o,l),u=Math.min(r,o,l);let h,g;const v=(u+d)/2;if(u===d)h=0,g=0;else{const _=d-u;switch(g=v<=.5?_/(d+u):_/(2-d-u),d){case r:h=(o-l)/_+(o<l?6:0);break;case o:h=(l-r)/_+2;break;case l:h=(r-o)/_+4;break}h/=6}return e.h=h,e.s=g,e.l=v,e}getRGB(e,t=At.workingColorSpace){return At.fromWorkingColorSpace(Tn.copy(this),t),e.r=Tn.r,e.g=Tn.g,e.b=Tn.b,e}getStyle(e=ai){At.fromWorkingColorSpace(Tn.copy(this),e);const t=Tn.r,r=Tn.g,o=Tn.b;return e!==ai?`color(${e} ${t.toFixed(3)} ${r.toFixed(3)} ${o.toFixed(3)})`:`rgb(${Math.round(t*255)},${Math.round(r*255)},${Math.round(o*255)})`}offsetHSL(e,t,r){return this.getHSL(Nr),this.setHSL(Nr.h+e,Nr.s+t,Nr.l+r)}add(e){return this.r+=e.r,this.g+=e.g,this.b+=e.b,this}addColors(e,t){return this.r=e.r+t.r,this.g=e.g+t.g,this.b=e.b+t.b,this}addScalar(e){return this.r+=e,this.g+=e,this.b+=e,this}sub(e){return this.r=Math.max(0,this.r-e.r),this.g=Math.max(0,this.g-e.g),this.b=Math.max(0,this.b-e.b),this}multiply(e){return this.r*=e.r,this.g*=e.g,this.b*=e.b,this}multiplyScalar(e){return this.r*=e,this.g*=e,this.b*=e,this}lerp(e,t){return this.r+=(e.r-this.r)*t,this.g+=(e.g-this.g)*t,this.b+=(e.b-this.b)*t,this}lerpColors(e,t,r){return this.r=e.r+(t.r-e.r)*r,this.g=e.g+(t.g-e.g)*r,this.b=e.b+(t.b-e.b)*r,this}lerpHSL(e,t){this.getHSL(Nr),e.getHSL(zl);const r=pd(Nr.h,zl.h,t),o=pd(Nr.s,zl.s,t),l=pd(Nr.l,zl.l,t);return this.setHSL(r,o,l),this}setFromVector3(e){return this.r=e.x,this.g=e.y,this.b=e.z,this}applyMatrix3(e){const t=this.r,r=this.g,o=this.b,l=e.elements;return this.r=l[0]*t+l[3]*r+l[6]*o,this.g=l[1]*t+l[4]*r+l[7]*o,this.b=l[2]*t+l[5]*r+l[8]*o,this}equals(e){return e.r===this.r&&e.g===this.g&&e.b===this.b}fromArray(e,t=0){return this.r=e[t],this.g=e[t+1],this.b=e[t+2],this}toArray(e=[],t=0){return e[t]=this.r,e[t+1]=this.g,e[t+2]=this.b,e}fromBufferAttribute(e,t){return this.r=e.getX(t),this.g=e.getY(t),this.b=e.getZ(t),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}}const Tn=new _t;_t.NAMES=Hg;let n1=0;class gs extends ms{static get type(){return"Material"}get type(){return this.constructor.type}set type(e){}constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:n1++}),this.uuid=nr(),this.name="",this.blending=co,this.side=kr,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=Kd,this.blendDst=Zd,this.blendEquation=os,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new _t(0,0,0),this.blendAlpha=0,this.depthFunc=fo,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=$m,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=Hs,this.stencilZFail=Hs,this.stencilZPass=Hs,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(e){this._alphaTest>0!=e>0&&this.version++,this._alphaTest=e}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(e){if(e!==void 0)for(const t in e){const r=e[t];if(r===void 0){console.warn(`THREE.Material: parameter '${t}' has value of undefined.`);continue}const o=this[t];if(o===void 0){console.warn(`THREE.Material: '${t}' is not a property of THREE.${this.type}.`);continue}o&&o.isColor?o.set(r):o&&o.isVector3&&r&&r.isVector3?o.copy(r):this[t]=r}}toJSON(e){const t=e===void 0||typeof e=="string";t&&(e={textures:{},images:{}});const r={metadata:{version:4.6,type:"Material",generator:"Material.toJSON"}};r.uuid=this.uuid,r.type=this.type,this.name!==""&&(r.name=this.name),this.color&&this.color.isColor&&(r.color=this.color.getHex()),this.roughness!==void 0&&(r.roughness=this.roughness),this.metalness!==void 0&&(r.metalness=this.metalness),this.sheen!==void 0&&(r.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(r.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(r.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(r.emissive=this.emissive.getHex()),this.emissiveIntensity!==void 0&&this.emissiveIntensity!==1&&(r.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(r.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(r.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(r.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(r.shininess=this.shininess),this.clearcoat!==void 0&&(r.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(r.clearcoatRoughness=this.clearcoatRoughness),this.clearcoatMap&&this.clearcoatMap.isTexture&&(r.clearcoatMap=this.clearcoatMap.toJSON(e).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(r.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(e).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(r.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(e).uuid,r.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.dispersion!==void 0&&(r.dispersion=this.dispersion),this.iridescence!==void 0&&(r.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(r.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessRange!==void 0&&(r.iridescenceThicknessRange=this.iridescenceThicknessRange),this.iridescenceMap&&this.iridescenceMap.isTexture&&(r.iridescenceMap=this.iridescenceMap.toJSON(e).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(r.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(e).uuid),this.anisotropy!==void 0&&(r.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(r.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(r.anisotropyMap=this.anisotropyMap.toJSON(e).uuid),this.map&&this.map.isTexture&&(r.map=this.map.toJSON(e).uuid),this.matcap&&this.matcap.isTexture&&(r.matcap=this.matcap.toJSON(e).uuid),this.alphaMap&&this.alphaMap.isTexture&&(r.alphaMap=this.alphaMap.toJSON(e).uuid),this.lightMap&&this.lightMap.isTexture&&(r.lightMap=this.lightMap.toJSON(e).uuid,r.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(r.aoMap=this.aoMap.toJSON(e).uuid,r.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(r.bumpMap=this.bumpMap.toJSON(e).uuid,r.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(r.normalMap=this.normalMap.toJSON(e).uuid,r.normalMapType=this.normalMapType,r.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(r.displacementMap=this.displacementMap.toJSON(e).uuid,r.displacementScale=this.displacementScale,r.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(r.roughnessMap=this.roughnessMap.toJSON(e).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(r.metalnessMap=this.metalnessMap.toJSON(e).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(r.emissiveMap=this.emissiveMap.toJSON(e).uuid),this.specularMap&&this.specularMap.isTexture&&(r.specularMap=this.specularMap.toJSON(e).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(r.specularIntensityMap=this.specularIntensityMap.toJSON(e).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(r.specularColorMap=this.specularColorMap.toJSON(e).uuid),this.envMap&&this.envMap.isTexture&&(r.envMap=this.envMap.toJSON(e).uuid,this.combine!==void 0&&(r.combine=this.combine)),this.envMapRotation!==void 0&&(r.envMapRotation=this.envMapRotation.toArray()),this.envMapIntensity!==void 0&&(r.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(r.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(r.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(r.gradientMap=this.gradientMap.toJSON(e).uuid),this.transmission!==void 0&&(r.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(r.transmissionMap=this.transmissionMap.toJSON(e).uuid),this.thickness!==void 0&&(r.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(r.thicknessMap=this.thicknessMap.toJSON(e).uuid),this.attenuationDistance!==void 0&&this.attenuationDistance!==1/0&&(r.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(r.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(r.size=this.size),this.shadowSide!==null&&(r.shadowSide=this.shadowSide),this.sizeAttenuation!==void 0&&(r.sizeAttenuation=this.sizeAttenuation),this.blending!==co&&(r.blending=this.blending),this.side!==kr&&(r.side=this.side),this.vertexColors===!0&&(r.vertexColors=!0),this.opacity<1&&(r.opacity=this.opacity),this.transparent===!0&&(r.transparent=!0),this.blendSrc!==Kd&&(r.blendSrc=this.blendSrc),this.blendDst!==Zd&&(r.blendDst=this.blendDst),this.blendEquation!==os&&(r.blendEquation=this.blendEquation),this.blendSrcAlpha!==null&&(r.blendSrcAlpha=this.blendSrcAlpha),this.blendDstAlpha!==null&&(r.blendDstAlpha=this.blendDstAlpha),this.blendEquationAlpha!==null&&(r.blendEquationAlpha=this.blendEquationAlpha),this.blendColor&&this.blendColor.isColor&&(r.blendColor=this.blendColor.getHex()),this.blendAlpha!==0&&(r.blendAlpha=this.blendAlpha),this.depthFunc!==fo&&(r.depthFunc=this.depthFunc),this.depthTest===!1&&(r.depthTest=this.depthTest),this.depthWrite===!1&&(r.depthWrite=this.depthWrite),this.colorWrite===!1&&(r.colorWrite=this.colorWrite),this.stencilWriteMask!==255&&(r.stencilWriteMask=this.stencilWriteMask),this.stencilFunc!==$m&&(r.stencilFunc=this.stencilFunc),this.stencilRef!==0&&(r.stencilRef=this.stencilRef),this.stencilFuncMask!==255&&(r.stencilFuncMask=this.stencilFuncMask),this.stencilFail!==Hs&&(r.stencilFail=this.stencilFail),this.stencilZFail!==Hs&&(r.stencilZFail=this.stencilZFail),this.stencilZPass!==Hs&&(r.stencilZPass=this.stencilZPass),this.stencilWrite===!0&&(r.stencilWrite=this.stencilWrite),this.rotation!==void 0&&this.rotation!==0&&(r.rotation=this.rotation),this.polygonOffset===!0&&(r.polygonOffset=!0),this.polygonOffsetFactor!==0&&(r.polygonOffsetFactor=this.polygonOffsetFactor),this.polygonOffsetUnits!==0&&(r.polygonOffsetUnits=this.polygonOffsetUnits),this.linewidth!==void 0&&this.linewidth!==1&&(r.linewidth=this.linewidth),this.dashSize!==void 0&&(r.dashSize=this.dashSize),this.gapSize!==void 0&&(r.gapSize=this.gapSize),this.scale!==void 0&&(r.scale=this.scale),this.dithering===!0&&(r.dithering=!0),this.alphaTest>0&&(r.alphaTest=this.alphaTest),this.alphaHash===!0&&(r.alphaHash=!0),this.alphaToCoverage===!0&&(r.alphaToCoverage=!0),this.premultipliedAlpha===!0&&(r.premultipliedAlpha=!0),this.forceSinglePass===!0&&(r.forceSinglePass=!0),this.wireframe===!0&&(r.wireframe=!0),this.wireframeLinewidth>1&&(r.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!=="round"&&(r.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!=="round"&&(r.wireframeLinejoin=this.wireframeLinejoin),this.flatShading===!0&&(r.flatShading=!0),this.visible===!1&&(r.visible=!1),this.toneMapped===!1&&(r.toneMapped=!1),this.fog===!1&&(r.fog=!1),Object.keys(this.userData).length>0&&(r.userData=this.userData);function o(l){const d=[];for(const u in l){const h=l[u];delete h.metadata,d.push(h)}return d}if(t){const l=o(e.textures),d=o(e.images);l.length>0&&(r.textures=l),d.length>0&&(r.images=d)}return r}clone(){return new this.constructor().copy(this)}copy(e){this.name=e.name,this.blending=e.blending,this.side=e.side,this.vertexColors=e.vertexColors,this.opacity=e.opacity,this.transparent=e.transparent,this.blendSrc=e.blendSrc,this.blendDst=e.blendDst,this.blendEquation=e.blendEquation,this.blendSrcAlpha=e.blendSrcAlpha,this.blendDstAlpha=e.blendDstAlpha,this.blendEquationAlpha=e.blendEquationAlpha,this.blendColor.copy(e.blendColor),this.blendAlpha=e.blendAlpha,this.depthFunc=e.depthFunc,this.depthTest=e.depthTest,this.depthWrite=e.depthWrite,this.stencilWriteMask=e.stencilWriteMask,this.stencilFunc=e.stencilFunc,this.stencilRef=e.stencilRef,this.stencilFuncMask=e.stencilFuncMask,this.stencilFail=e.stencilFail,this.stencilZFail=e.stencilZFail,this.stencilZPass=e.stencilZPass,this.stencilWrite=e.stencilWrite;const t=e.clippingPlanes;let r=null;if(t!==null){const o=t.length;r=new Array(o);for(let l=0;l!==o;++l)r[l]=t[l].clone()}return this.clippingPlanes=r,this.clipIntersection=e.clipIntersection,this.clipShadows=e.clipShadows,this.shadowSide=e.shadowSide,this.colorWrite=e.colorWrite,this.precision=e.precision,this.polygonOffset=e.polygonOffset,this.polygonOffsetFactor=e.polygonOffsetFactor,this.polygonOffsetUnits=e.polygonOffsetUnits,this.dithering=e.dithering,this.alphaTest=e.alphaTest,this.alphaHash=e.alphaHash,this.alphaToCoverage=e.alphaToCoverage,this.premultipliedAlpha=e.premultipliedAlpha,this.forceSinglePass=e.forceSinglePass,this.visible=e.visible,this.toneMapped=e.toneMapped,this.userData=JSON.parse(JSON.stringify(e.userData)),this}dispose(){this.dispatchEvent({type:"dispose"})}set needsUpdate(e){e===!0&&this.version++}onBuild(){console.warn("Material: onBuild() has been removed.")}}class Or extends gs{static get type(){return"MeshBasicMaterial"}constructor(e){super(),this.isMeshBasicMaterial=!0,this.color=new _t(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Ii,this.combine=Eg,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.specularMap=e.specularMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.combine=e.combine,this.reflectivity=e.reflectivity,this.refractionRatio=e.refractionRatio,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.fog=e.fog,this}}const tn=new V,Bl=new Ce;class wi{constructor(e,t,r=!1){if(Array.isArray(e))throw new TypeError("THREE.BufferAttribute: array should be a Typed Array.");this.isBufferAttribute=!0,this.name="",this.array=e,this.itemSize=t,this.count=e!==void 0?e.length/t:0,this.normalized=r,this.usage=Uh,this.updateRanges=[],this.gpuType=er,this.version=0}onUploadCallback(){}set needsUpdate(e){e===!0&&this.version++}setUsage(e){return this.usage=e,this}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}copy(e){return this.name=e.name,this.array=new e.array.constructor(e.array),this.itemSize=e.itemSize,this.count=e.count,this.normalized=e.normalized,this.usage=e.usage,this.gpuType=e.gpuType,this}copyAt(e,t,r){e*=this.itemSize,r*=t.itemSize;for(let o=0,l=this.itemSize;o<l;o++)this.array[e+o]=t.array[r+o];return this}copyArray(e){return this.array.set(e),this}applyMatrix3(e){if(this.itemSize===2)for(let t=0,r=this.count;t<r;t++)Bl.fromBufferAttribute(this,t),Bl.applyMatrix3(e),this.setXY(t,Bl.x,Bl.y);else if(this.itemSize===3)for(let t=0,r=this.count;t<r;t++)tn.fromBufferAttribute(this,t),tn.applyMatrix3(e),this.setXYZ(t,tn.x,tn.y,tn.z);return this}applyMatrix4(e){for(let t=0,r=this.count;t<r;t++)tn.fromBufferAttribute(this,t),tn.applyMatrix4(e),this.setXYZ(t,tn.x,tn.y,tn.z);return this}applyNormalMatrix(e){for(let t=0,r=this.count;t<r;t++)tn.fromBufferAttribute(this,t),tn.applyNormalMatrix(e),this.setXYZ(t,tn.x,tn.y,tn.z);return this}transformDirection(e){for(let t=0,r=this.count;t<r;t++)tn.fromBufferAttribute(this,t),tn.transformDirection(e),this.setXYZ(t,tn.x,tn.y,tn.z);return this}set(e,t=0){return this.array.set(e,t),this}getComponent(e,t){let r=this.array[e*this.itemSize+t];return this.normalized&&(r=Li(r,this.array)),r}setComponent(e,t,r){return this.normalized&&(r=Ot(r,this.array)),this.array[e*this.itemSize+t]=r,this}getX(e){let t=this.array[e*this.itemSize];return this.normalized&&(t=Li(t,this.array)),t}setX(e,t){return this.normalized&&(t=Ot(t,this.array)),this.array[e*this.itemSize]=t,this}getY(e){let t=this.array[e*this.itemSize+1];return this.normalized&&(t=Li(t,this.array)),t}setY(e,t){return this.normalized&&(t=Ot(t,this.array)),this.array[e*this.itemSize+1]=t,this}getZ(e){let t=this.array[e*this.itemSize+2];return this.normalized&&(t=Li(t,this.array)),t}setZ(e,t){return this.normalized&&(t=Ot(t,this.array)),this.array[e*this.itemSize+2]=t,this}getW(e){let t=this.array[e*this.itemSize+3];return this.normalized&&(t=Li(t,this.array)),t}setW(e,t){return this.normalized&&(t=Ot(t,this.array)),this.array[e*this.itemSize+3]=t,this}setXY(e,t,r){return e*=this.itemSize,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array)),this.array[e+0]=t,this.array[e+1]=r,this}setXYZ(e,t,r,o){return e*=this.itemSize,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array),o=Ot(o,this.array)),this.array[e+0]=t,this.array[e+1]=r,this.array[e+2]=o,this}setXYZW(e,t,r,o,l){return e*=this.itemSize,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array),o=Ot(o,this.array),l=Ot(l,this.array)),this.array[e+0]=t,this.array[e+1]=r,this.array[e+2]=o,this.array[e+3]=l,this}onUpload(e){return this.onUploadCallback=e,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){const e={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return this.name!==""&&(e.name=this.name),this.usage!==Uh&&(e.usage=this.usage),e}}class jg extends wi{constructor(e,t,r){super(new Uint16Array(e),t,r)}}class Vg extends wi{constructor(e,t,r){super(new Uint32Array(e),t,r)}}class nn extends wi{constructor(e,t,r){super(new Float32Array(e),t,r)}}let i1=0;const oi=new Bt,Ld=new cn,Zs=new V,Kn=new wa,ia=new wa,mn=new V;class An extends ms{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:i1++}),this.uuid=nr(),this.name="",this.type="BufferGeometry",this.index=null,this.indirect=null,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={}}getIndex(){return this.index}setIndex(e){return Array.isArray(e)?this.index=new(Fg(e)?Vg:jg)(e,1):this.index=e,this}setIndirect(e){return this.indirect=e,this}getIndirect(){return this.indirect}getAttribute(e){return this.attributes[e]}setAttribute(e,t){return this.attributes[e]=t,this}deleteAttribute(e){return delete this.attributes[e],this}hasAttribute(e){return this.attributes[e]!==void 0}addGroup(e,t,r=0){this.groups.push({start:e,count:t,materialIndex:r})}clearGroups(){this.groups=[]}setDrawRange(e,t){this.drawRange.start=e,this.drawRange.count=t}applyMatrix4(e){const t=this.attributes.position;t!==void 0&&(t.applyMatrix4(e),t.needsUpdate=!0);const r=this.attributes.normal;if(r!==void 0){const l=new ft().getNormalMatrix(e);r.applyNormalMatrix(l),r.needsUpdate=!0}const o=this.attributes.tangent;return o!==void 0&&(o.transformDirection(e),o.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this}applyQuaternion(e){return oi.makeRotationFromQuaternion(e),this.applyMatrix4(oi),this}rotateX(e){return oi.makeRotationX(e),this.applyMatrix4(oi),this}rotateY(e){return oi.makeRotationY(e),this.applyMatrix4(oi),this}rotateZ(e){return oi.makeRotationZ(e),this.applyMatrix4(oi),this}translate(e,t,r){return oi.makeTranslation(e,t,r),this.applyMatrix4(oi),this}scale(e,t,r){return oi.makeScale(e,t,r),this.applyMatrix4(oi),this}lookAt(e){return Ld.lookAt(e),Ld.updateMatrix(),this.applyMatrix4(Ld.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(Zs).negate(),this.translate(Zs.x,Zs.y,Zs.z),this}setFromPoints(e){const t=this.getAttribute("position");if(t===void 0){const r=[];for(let o=0,l=e.length;o<l;o++){const d=e[o];r.push(d.x,d.y,d.z||0)}this.setAttribute("position",new nn(r,3))}else{for(let r=0,o=t.count;r<o;r++){const l=e[r];t.setXYZ(r,l.x,l.y,l.z||0)}e.length>t.count&&console.warn("THREE.BufferGeometry: Buffer size too small for points data. Use .dispose() and create a new geometry."),t.needsUpdate=!0}return this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new wa);const e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){console.error("THREE.BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box.",this),this.boundingBox.set(new V(-1/0,-1/0,-1/0),new V(1/0,1/0,1/0));return}if(e!==void 0){if(this.boundingBox.setFromBufferAttribute(e),t)for(let r=0,o=t.length;r<o;r++){const l=t[r];Kn.setFromBufferAttribute(l),this.morphTargetsRelative?(mn.addVectors(this.boundingBox.min,Kn.min),this.boundingBox.expandByPoint(mn),mn.addVectors(this.boundingBox.max,Kn.max),this.boundingBox.expandByPoint(mn)):(this.boundingBox.expandByPoint(Kn.min),this.boundingBox.expandByPoint(Kn.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&console.error('THREE.BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.',this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new Tc);const e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){console.error("THREE.BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere.",this),this.boundingSphere.set(new V,1/0);return}if(e){const r=this.boundingSphere.center;if(Kn.setFromBufferAttribute(e),t)for(let l=0,d=t.length;l<d;l++){const u=t[l];ia.setFromBufferAttribute(u),this.morphTargetsRelative?(mn.addVectors(Kn.min,ia.min),Kn.expandByPoint(mn),mn.addVectors(Kn.max,ia.max),Kn.expandByPoint(mn)):(Kn.expandByPoint(ia.min),Kn.expandByPoint(ia.max))}Kn.getCenter(r);let o=0;for(let l=0,d=e.count;l<d;l++)mn.fromBufferAttribute(e,l),o=Math.max(o,r.distanceToSquared(mn));if(t)for(let l=0,d=t.length;l<d;l++){const u=t[l],h=this.morphTargetsRelative;for(let g=0,v=u.count;g<v;g++)mn.fromBufferAttribute(u,g),h&&(Zs.fromBufferAttribute(e,g),mn.add(Zs)),o=Math.max(o,r.distanceToSquared(mn))}this.boundingSphere.radius=Math.sqrt(o),isNaN(this.boundingSphere.radius)&&console.error('THREE.BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.',this)}}computeTangents(){const e=this.index,t=this.attributes;if(e===null||t.position===void 0||t.normal===void 0||t.uv===void 0){console.error("THREE.BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)");return}const r=t.position,o=t.normal,l=t.uv;this.hasAttribute("tangent")===!1&&this.setAttribute("tangent",new wi(new Float32Array(4*r.count),4));const d=this.getAttribute("tangent"),u=[],h=[];for(let U=0;U<r.count;U++)u[U]=new V,h[U]=new V;const g=new V,v=new V,_=new V,y=new Ce,M=new Ce,E=new Ce,w=new V,S=new V;function p(U,P,b){g.fromBufferAttribute(r,U),v.fromBufferAttribute(r,P),_.fromBufferAttribute(r,b),y.fromBufferAttribute(l,U),M.fromBufferAttribute(l,P),E.fromBufferAttribute(l,b),v.sub(g),_.sub(g),M.sub(y),E.sub(y);const z=1/(M.x*E.y-E.x*M.y);isFinite(z)&&(w.copy(v).multiplyScalar(E.y).addScaledVector(_,-M.y).multiplyScalar(z),S.copy(_).multiplyScalar(M.x).addScaledVector(v,-E.x).multiplyScalar(z),u[U].add(w),u[P].add(w),u[b].add(w),h[U].add(S),h[P].add(S),h[b].add(S))}let N=this.groups;N.length===0&&(N=[{start:0,count:e.count}]);for(let U=0,P=N.length;U<P;++U){const b=N[U],z=b.start,ee=b.count;for(let q=z,le=z+ee;q<le;q+=3)p(e.getX(q+0),e.getX(q+1),e.getX(q+2))}const C=new V,T=new V,B=new V,O=new V;function I(U){B.fromBufferAttribute(o,U),O.copy(B);const P=u[U];C.copy(P),C.sub(B.multiplyScalar(B.dot(P))).normalize(),T.crossVectors(O,P);const z=T.dot(h[U])<0?-1:1;d.setXYZW(U,C.x,C.y,C.z,z)}for(let U=0,P=N.length;U<P;++U){const b=N[U],z=b.start,ee=b.count;for(let q=z,le=z+ee;q<le;q+=3)I(e.getX(q+0)),I(e.getX(q+1)),I(e.getX(q+2))}}computeVertexNormals(){const e=this.index,t=this.getAttribute("position");if(t!==void 0){let r=this.getAttribute("normal");if(r===void 0)r=new wi(new Float32Array(t.count*3),3),this.setAttribute("normal",r);else for(let y=0,M=r.count;y<M;y++)r.setXYZ(y,0,0,0);const o=new V,l=new V,d=new V,u=new V,h=new V,g=new V,v=new V,_=new V;if(e)for(let y=0,M=e.count;y<M;y+=3){const E=e.getX(y+0),w=e.getX(y+1),S=e.getX(y+2);o.fromBufferAttribute(t,E),l.fromBufferAttribute(t,w),d.fromBufferAttribute(t,S),v.subVectors(d,l),_.subVectors(o,l),v.cross(_),u.fromBufferAttribute(r,E),h.fromBufferAttribute(r,w),g.fromBufferAttribute(r,S),u.add(v),h.add(v),g.add(v),r.setXYZ(E,u.x,u.y,u.z),r.setXYZ(w,h.x,h.y,h.z),r.setXYZ(S,g.x,g.y,g.z)}else for(let y=0,M=t.count;y<M;y+=3)o.fromBufferAttribute(t,y+0),l.fromBufferAttribute(t,y+1),d.fromBufferAttribute(t,y+2),v.subVectors(d,l),_.subVectors(o,l),v.cross(_),r.setXYZ(y+0,v.x,v.y,v.z),r.setXYZ(y+1,v.x,v.y,v.z),r.setXYZ(y+2,v.x,v.y,v.z);this.normalizeNormals(),r.needsUpdate=!0}}normalizeNormals(){const e=this.attributes.normal;for(let t=0,r=e.count;t<r;t++)mn.fromBufferAttribute(e,t),mn.normalize(),e.setXYZ(t,mn.x,mn.y,mn.z)}toNonIndexed(){function e(u,h){const g=u.array,v=u.itemSize,_=u.normalized,y=new g.constructor(h.length*v);let M=0,E=0;for(let w=0,S=h.length;w<S;w++){u.isInterleavedBufferAttribute?M=h[w]*u.data.stride+u.offset:M=h[w]*v;for(let p=0;p<v;p++)y[E++]=g[M++]}return new wi(y,v,_)}if(this.index===null)return console.warn("THREE.BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed."),this;const t=new An,r=this.index.array,o=this.attributes;for(const u in o){const h=o[u],g=e(h,r);t.setAttribute(u,g)}const l=this.morphAttributes;for(const u in l){const h=[],g=l[u];for(let v=0,_=g.length;v<_;v++){const y=g[v],M=e(y,r);h.push(M)}t.morphAttributes[u]=h}t.morphTargetsRelative=this.morphTargetsRelative;const d=this.groups;for(let u=0,h=d.length;u<h;u++){const g=d[u];t.addGroup(g.start,g.count,g.materialIndex)}return t}toJSON(){const e={metadata:{version:4.6,type:"BufferGeometry",generator:"BufferGeometry.toJSON"}};if(e.uuid=this.uuid,e.type=this.type,this.name!==""&&(e.name=this.name),Object.keys(this.userData).length>0&&(e.userData=this.userData),this.parameters!==void 0){const h=this.parameters;for(const g in h)h[g]!==void 0&&(e[g]=h[g]);return e}e.data={attributes:{}};const t=this.index;t!==null&&(e.data.index={type:t.array.constructor.name,array:Array.prototype.slice.call(t.array)});const r=this.attributes;for(const h in r){const g=r[h];e.data.attributes[h]=g.toJSON(e.data)}const o={};let l=!1;for(const h in this.morphAttributes){const g=this.morphAttributes[h],v=[];for(let _=0,y=g.length;_<y;_++){const M=g[_];v.push(M.toJSON(e.data))}v.length>0&&(o[h]=v,l=!0)}l&&(e.data.morphAttributes=o,e.data.morphTargetsRelative=this.morphTargetsRelative);const d=this.groups;d.length>0&&(e.data.groups=JSON.parse(JSON.stringify(d)));const u=this.boundingSphere;return u!==null&&(e.data.boundingSphere={center:u.center.toArray(),radius:u.radius}),e}clone(){return new this.constructor().copy(this)}copy(e){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;const t={};this.name=e.name;const r=e.index;r!==null&&this.setIndex(r.clone(t));const o=e.attributes;for(const g in o){const v=o[g];this.setAttribute(g,v.clone(t))}const l=e.morphAttributes;for(const g in l){const v=[],_=l[g];for(let y=0,M=_.length;y<M;y++)v.push(_[y].clone(t));this.morphAttributes[g]=v}this.morphTargetsRelative=e.morphTargetsRelative;const d=e.groups;for(let g=0,v=d.length;g<v;g++){const _=d[g];this.addGroup(_.start,_.count,_.materialIndex)}const u=e.boundingBox;u!==null&&(this.boundingBox=u.clone());const h=e.boundingSphere;return h!==null&&(this.boundingSphere=h.clone()),this.drawRange.start=e.drawRange.start,this.drawRange.count=e.drawRange.count,this.userData=e.userData,this}dispose(){this.dispatchEvent({type:"dispose"})}}const d0=new Bt,ts=new Ac,Hl=new Tc,h0=new V,jl=new V,Vl=new V,Gl=new V,Dd=new V,Wl=new V,f0=new V,Xl=new V;class vt extends cn{constructor(e=new An,t=new Or){super(),this.isMesh=!0,this.type="Mesh",this.geometry=e,this.material=t,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),e.morphTargetInfluences!==void 0&&(this.morphTargetInfluences=e.morphTargetInfluences.slice()),e.morphTargetDictionary!==void 0&&(this.morphTargetDictionary=Object.assign({},e.morphTargetDictionary)),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}updateMorphTargets(){const t=this.geometry.morphAttributes,r=Object.keys(t);if(r.length>0){const o=t[r[0]];if(o!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let l=0,d=o.length;l<d;l++){const u=o[l].name||String(l);this.morphTargetInfluences.push(0),this.morphTargetDictionary[u]=l}}}}getVertexPosition(e,t){const r=this.geometry,o=r.attributes.position,l=r.morphAttributes.position,d=r.morphTargetsRelative;t.fromBufferAttribute(o,e);const u=this.morphTargetInfluences;if(l&&u){Wl.set(0,0,0);for(let h=0,g=l.length;h<g;h++){const v=u[h],_=l[h];v!==0&&(Dd.fromBufferAttribute(_,e),d?Wl.addScaledVector(Dd,v):Wl.addScaledVector(Dd.sub(t),v))}t.add(Wl)}return t}raycast(e,t){const r=this.geometry,o=this.material,l=this.matrixWorld;o!==void 0&&(r.boundingSphere===null&&r.computeBoundingSphere(),Hl.copy(r.boundingSphere),Hl.applyMatrix4(l),ts.copy(e.ray).recast(e.near),!(Hl.containsPoint(ts.origin)===!1&&(ts.intersectSphere(Hl,h0)===null||ts.origin.distanceToSquared(h0)>(e.far-e.near)**2))&&(d0.copy(l).invert(),ts.copy(e.ray).applyMatrix4(d0),!(r.boundingBox!==null&&ts.intersectsBox(r.boundingBox)===!1)&&this._computeIntersections(e,t,ts)))}_computeIntersections(e,t,r){let o;const l=this.geometry,d=this.material,u=l.index,h=l.attributes.position,g=l.attributes.uv,v=l.attributes.uv1,_=l.attributes.normal,y=l.groups,M=l.drawRange;if(u!==null)if(Array.isArray(d))for(let E=0,w=y.length;E<w;E++){const S=y[E],p=d[S.materialIndex],N=Math.max(S.start,M.start),C=Math.min(u.count,Math.min(S.start+S.count,M.start+M.count));for(let T=N,B=C;T<B;T+=3){const O=u.getX(T),I=u.getX(T+1),U=u.getX(T+2);o=Yl(this,p,e,r,g,v,_,O,I,U),o&&(o.faceIndex=Math.floor(T/3),o.face.materialIndex=S.materialIndex,t.push(o))}}else{const E=Math.max(0,M.start),w=Math.min(u.count,M.start+M.count);for(let S=E,p=w;S<p;S+=3){const N=u.getX(S),C=u.getX(S+1),T=u.getX(S+2);o=Yl(this,d,e,r,g,v,_,N,C,T),o&&(o.faceIndex=Math.floor(S/3),t.push(o))}}else if(h!==void 0)if(Array.isArray(d))for(let E=0,w=y.length;E<w;E++){const S=y[E],p=d[S.materialIndex],N=Math.max(S.start,M.start),C=Math.min(h.count,Math.min(S.start+S.count,M.start+M.count));for(let T=N,B=C;T<B;T+=3){const O=T,I=T+1,U=T+2;o=Yl(this,p,e,r,g,v,_,O,I,U),o&&(o.faceIndex=Math.floor(T/3),o.face.materialIndex=S.materialIndex,t.push(o))}}else{const E=Math.max(0,M.start),w=Math.min(h.count,M.start+M.count);for(let S=E,p=w;S<p;S+=3){const N=S,C=S+1,T=S+2;o=Yl(this,d,e,r,g,v,_,N,C,T),o&&(o.faceIndex=Math.floor(S/3),t.push(o))}}}}function r1(s,e,t,r,o,l,d,u){let h;if(e.side===Gn?h=r.intersectTriangle(d,l,o,!0,u):h=r.intersectTriangle(o,l,d,e.side===kr,u),h===null)return null;Xl.copy(u),Xl.applyMatrix4(s.matrixWorld);const g=t.ray.origin.distanceTo(Xl);return g<t.near||g>t.far?null:{distance:g,point:Xl.clone(),object:s}}function Yl(s,e,t,r,o,l,d,u,h,g){s.getVertexPosition(u,jl),s.getVertexPosition(h,Vl),s.getVertexPosition(g,Gl);const v=r1(s,e,t,r,jl,Vl,Gl,f0);if(v){const _=new V;ci.getBarycoord(f0,jl,Vl,Gl,_),o&&(v.uv=ci.getInterpolatedAttribute(o,u,h,g,_,new Ce)),l&&(v.uv1=ci.getInterpolatedAttribute(l,u,h,g,_,new Ce)),d&&(v.normal=ci.getInterpolatedAttribute(d,u,h,g,_,new V),v.normal.dot(r.direction)>0&&v.normal.multiplyScalar(-1));const y={a:u,b:h,c:g,normal:new V,materialIndex:0};ci.getNormal(jl,Vl,Gl,y.normal),v.face=y,v.barycoord=_}return v}class Gt extends An{constructor(e=1,t=1,r=1,o=1,l=1,d=1){super(),this.type="BoxGeometry",this.parameters={width:e,height:t,depth:r,widthSegments:o,heightSegments:l,depthSegments:d};const u=this;o=Math.floor(o),l=Math.floor(l),d=Math.floor(d);const h=[],g=[],v=[],_=[];let y=0,M=0;E("z","y","x",-1,-1,r,t,e,d,l,0),E("z","y","x",1,-1,r,t,-e,d,l,1),E("x","z","y",1,1,e,r,t,o,d,2),E("x","z","y",1,-1,e,r,-t,o,d,3),E("x","y","z",1,-1,e,t,r,o,l,4),E("x","y","z",-1,-1,e,t,-r,o,l,5),this.setIndex(h),this.setAttribute("position",new nn(g,3)),this.setAttribute("normal",new nn(v,3)),this.setAttribute("uv",new nn(_,2));function E(w,S,p,N,C,T,B,O,I,U,P){const b=T/I,z=B/U,ee=T/2,q=B/2,le=O/2,he=I+1,se=U+1;let ue=0,j=0;const de=new V;for(let oe=0;oe<se;oe++){const F=oe*z-q;for(let re=0;re<he;re++){const Re=re*b-ee;de[w]=Re*N,de[S]=F*C,de[p]=le,g.push(de.x,de.y,de.z),de[w]=0,de[S]=0,de[p]=O>0?1:-1,v.push(de.x,de.y,de.z),_.push(re/I),_.push(1-oe/U),ue+=1}}for(let oe=0;oe<U;oe++)for(let F=0;F<I;F++){const re=y+F+he*oe,Re=y+F+he*(oe+1),Z=y+(F+1)+he*(oe+1),ce=y+(F+1)+he*oe;h.push(re,Re,ce),h.push(Re,Z,ce),j+=6}u.addGroup(M,j,P),M+=j,y+=ue}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(e){return new Gt(e.width,e.height,e.depth,e.widthSegments,e.heightSegments,e.depthSegments)}}function vo(s){const e={};for(const t in s){e[t]={};for(const r in s[t]){const o=s[t][r];o&&(o.isColor||o.isMatrix3||o.isMatrix4||o.isVector2||o.isVector3||o.isVector4||o.isTexture||o.isQuaternion)?o.isRenderTargetTexture?(console.warn("UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms()."),e[t][r]=null):e[t][r]=o.clone():Array.isArray(o)?e[t][r]=o.slice():e[t][r]=o}}return e}function Dn(s){const e={};for(let t=0;t<s.length;t++){const r=vo(s[t]);for(const o in r)e[o]=r[o]}return e}function s1(s){const e=[];for(let t=0;t<s.length;t++)e.push(s[t].clone());return e}function Gg(s){const e=s.getRenderTarget();return e===null?s.outputColorSpace:e.isXRRenderTarget===!0?e.texture.colorSpace:At.workingColorSpace}const o1={clone:vo,merge:Dn};var a1=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,l1=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`;class Fr extends gs{static get type(){return"ShaderMaterial"}constructor(e){super(),this.isShaderMaterial=!0,this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=a1,this.fragmentShader=l1,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,e!==void 0&&this.setValues(e)}copy(e){return super.copy(e),this.fragmentShader=e.fragmentShader,this.vertexShader=e.vertexShader,this.uniforms=vo(e.uniforms),this.uniformsGroups=s1(e.uniformsGroups),this.defines=Object.assign({},e.defines),this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.fog=e.fog,this.lights=e.lights,this.clipping=e.clipping,this.extensions=Object.assign({},e.extensions),this.glslVersion=e.glslVersion,this}toJSON(e){const t=super.toJSON(e);t.glslVersion=this.glslVersion,t.uniforms={};for(const o in this.uniforms){const d=this.uniforms[o].value;d&&d.isTexture?t.uniforms[o]={type:"t",value:d.toJSON(e).uuid}:d&&d.isColor?t.uniforms[o]={type:"c",value:d.getHex()}:d&&d.isVector2?t.uniforms[o]={type:"v2",value:d.toArray()}:d&&d.isVector3?t.uniforms[o]={type:"v3",value:d.toArray()}:d&&d.isVector4?t.uniforms[o]={type:"v4",value:d.toArray()}:d&&d.isMatrix3?t.uniforms[o]={type:"m3",value:d.toArray()}:d&&d.isMatrix4?t.uniforms[o]={type:"m4",value:d.toArray()}:t.uniforms[o]={value:d}}Object.keys(this.defines).length>0&&(t.defines=this.defines),t.vertexShader=this.vertexShader,t.fragmentShader=this.fragmentShader,t.lights=this.lights,t.clipping=this.clipping;const r={};for(const o in this.extensions)this.extensions[o]===!0&&(r[o]=!0);return Object.keys(r).length>0&&(t.extensions=r),t}}class Wg extends cn{constructor(){super(),this.isCamera=!0,this.type="Camera",this.matrixWorldInverse=new Bt,this.projectionMatrix=new Bt,this.projectionMatrixInverse=new Bt,this.coordinateSystem=tr}copy(e,t){return super.copy(e,t),this.matrixWorldInverse.copy(e.matrixWorldInverse),this.projectionMatrix.copy(e.projectionMatrix),this.projectionMatrixInverse.copy(e.projectionMatrixInverse),this.coordinateSystem=e.coordinateSystem,this}getWorldDirection(e){return super.getWorldDirection(e).negate()}updateMatrixWorld(e){super.updateMatrixWorld(e),this.matrixWorldInverse.copy(this.matrixWorld).invert()}updateWorldMatrix(e,t){super.updateWorldMatrix(e,t),this.matrixWorldInverse.copy(this.matrixWorld).invert()}clone(){return new this.constructor().copy(this)}}const Pr=new V,p0=new Ce,m0=new Ce;class li extends Wg{constructor(e=50,t=1,r=.1,o=2e3){super(),this.isPerspectiveCamera=!0,this.type="PerspectiveCamera",this.fov=e,this.zoom=1,this.near=r,this.far=o,this.focus=10,this.aspect=t,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.fov=e.fov,this.zoom=e.zoom,this.near=e.near,this.far=e.far,this.focus=e.focus,this.aspect=e.aspect,this.view=e.view===null?null:Object.assign({},e.view),this.filmGauge=e.filmGauge,this.filmOffset=e.filmOffset,this}setFocalLength(e){const t=.5*this.getFilmHeight()/e;this.fov=Oh*2*Math.atan(t),this.updateProjectionMatrix()}getFocalLength(){const e=Math.tan(hc*.5*this.fov);return .5*this.getFilmHeight()/e}getEffectiveFOV(){return Oh*2*Math.atan(Math.tan(hc*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(e,t,r){Pr.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),t.set(Pr.x,Pr.y).multiplyScalar(-e/Pr.z),Pr.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),r.set(Pr.x,Pr.y).multiplyScalar(-e/Pr.z)}getViewSize(e,t){return this.getViewBounds(e,p0,m0),t.subVectors(m0,p0)}setViewOffset(e,t,r,o,l,d){this.aspect=e/t,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=r,this.view.offsetY=o,this.view.width=l,this.view.height=d,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){const e=this.near;let t=e*Math.tan(hc*.5*this.fov)/this.zoom,r=2*t,o=this.aspect*r,l=-.5*o;const d=this.view;if(this.view!==null&&this.view.enabled){const h=d.fullWidth,g=d.fullHeight;l+=d.offsetX*o/h,t-=d.offsetY*r/g,o*=d.width/h,r*=d.height/g}const u=this.filmOffset;u!==0&&(l+=e*u/this.getFilmWidth()),this.projectionMatrix.makePerspective(l,l+o,t,t-r,e,this.far,this.coordinateSystem),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){const t=super.toJSON(e);return t.object.fov=this.fov,t.object.zoom=this.zoom,t.object.near=this.near,t.object.far=this.far,t.object.focus=this.focus,t.object.aspect=this.aspect,this.view!==null&&(t.object.view=Object.assign({},this.view)),t.object.filmGauge=this.filmGauge,t.object.filmOffset=this.filmOffset,t}}const Js=-90,Qs=1;class c1 extends cn{constructor(e,t,r){super(),this.type="CubeCamera",this.renderTarget=r,this.coordinateSystem=null,this.activeMipmapLevel=0;const o=new li(Js,Qs,e,t);o.layers=this.layers,this.add(o);const l=new li(Js,Qs,e,t);l.layers=this.layers,this.add(l);const d=new li(Js,Qs,e,t);d.layers=this.layers,this.add(d);const u=new li(Js,Qs,e,t);u.layers=this.layers,this.add(u);const h=new li(Js,Qs,e,t);h.layers=this.layers,this.add(h);const g=new li(Js,Qs,e,t);g.layers=this.layers,this.add(g)}updateCoordinateSystem(){const e=this.coordinateSystem,t=this.children.concat(),[r,o,l,d,u,h]=t;for(const g of t)this.remove(g);if(e===tr)r.up.set(0,1,0),r.lookAt(1,0,0),o.up.set(0,1,0),o.lookAt(-1,0,0),l.up.set(0,0,-1),l.lookAt(0,1,0),d.up.set(0,0,1),d.lookAt(0,-1,0),u.up.set(0,1,0),u.lookAt(0,0,1),h.up.set(0,1,0),h.lookAt(0,0,-1);else if(e===xc)r.up.set(0,-1,0),r.lookAt(-1,0,0),o.up.set(0,-1,0),o.lookAt(1,0,0),l.up.set(0,0,1),l.lookAt(0,1,0),d.up.set(0,0,-1),d.lookAt(0,-1,0),u.up.set(0,-1,0),u.lookAt(0,0,1),h.up.set(0,-1,0),h.lookAt(0,0,-1);else throw new Error("THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: "+e);for(const g of t)this.add(g),g.updateMatrixWorld()}update(e,t){this.parent===null&&this.updateMatrixWorld();const{renderTarget:r,activeMipmapLevel:o}=this;this.coordinateSystem!==e.coordinateSystem&&(this.coordinateSystem=e.coordinateSystem,this.updateCoordinateSystem());const[l,d,u,h,g,v]=this.children,_=e.getRenderTarget(),y=e.getActiveCubeFace(),M=e.getActiveMipmapLevel(),E=e.xr.enabled;e.xr.enabled=!1;const w=r.texture.generateMipmaps;r.texture.generateMipmaps=!1,e.setRenderTarget(r,0,o),e.render(t,l),e.setRenderTarget(r,1,o),e.render(t,d),e.setRenderTarget(r,2,o),e.render(t,u),e.setRenderTarget(r,3,o),e.render(t,h),e.setRenderTarget(r,4,o),e.render(t,g),r.texture.generateMipmaps=w,e.setRenderTarget(r,5,o),e.render(t,v),e.setRenderTarget(_,y,M),e.xr.enabled=E,r.texture.needsPMREMUpdate=!0}}class Xg extends In{constructor(e,t,r,o,l,d,u,h,g,v){e=e!==void 0?e:[],t=t!==void 0?t:po,super(e,t,r,o,l,d,u,h,g,v),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(e){this.image=e}}class u1 extends ds{constructor(e=1,t={}){super(e,e,t),this.isWebGLCubeRenderTarget=!0;const r={width:e,height:e,depth:1},o=[r,r,r,r,r,r];this.texture=new Xg(o,t.mapping,t.wrapS,t.wrapT,t.magFilter,t.minFilter,t.format,t.type,t.anisotropy,t.colorSpace),this.texture.isRenderTargetTexture=!0,this.texture.generateMipmaps=t.generateMipmaps!==void 0?t.generateMipmaps:!1,this.texture.minFilter=t.minFilter!==void 0?t.minFilter:Di}fromEquirectangularTexture(e,t){this.texture.type=t.type,this.texture.colorSpace=t.colorSpace,this.texture.generateMipmaps=t.generateMipmaps,this.texture.minFilter=t.minFilter,this.texture.magFilter=t.magFilter;const r={uniforms:{tEquirect:{value:null}},vertexShader:`

				varying vec3 vWorldDirection;

				vec3 transformDirection( in vec3 dir, in mat4 matrix ) {

					return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );

				}

				void main() {

					vWorldDirection = transformDirection( position, modelMatrix );

					#include <begin_vertex>
					#include <project_vertex>

				}
			`,fragmentShader:`

				uniform sampler2D tEquirect;

				varying vec3 vWorldDirection;

				#include <common>

				void main() {

					vec3 direction = normalize( vWorldDirection );

					vec2 sampleUV = equirectUv( direction );

					gl_FragColor = texture2D( tEquirect, sampleUV );

				}
			`},o=new Gt(5,5,5),l=new Fr({name:"CubemapFromEquirect",uniforms:vo(r.uniforms),vertexShader:r.vertexShader,fragmentShader:r.fragmentShader,side:Gn,blending:Ir});l.uniforms.tEquirect.value=t;const d=new vt(o,l),u=t.minFilter;return t.minFilter===cs&&(t.minFilter=Di),new c1(1,10,this).update(e,d),t.minFilter=u,d.geometry.dispose(),d.material.dispose(),this}clear(e,t,r,o){const l=e.getRenderTarget();for(let d=0;d<6;d++)e.setRenderTarget(this,d),e.clear(t,r,o);e.setRenderTarget(l)}}const Id=new V,d1=new V,h1=new ft;class Lr{constructor(e=new V(1,0,0),t=0){this.isPlane=!0,this.normal=e,this.constant=t}set(e,t){return this.normal.copy(e),this.constant=t,this}setComponents(e,t,r,o){return this.normal.set(e,t,r),this.constant=o,this}setFromNormalAndCoplanarPoint(e,t){return this.normal.copy(e),this.constant=-t.dot(this.normal),this}setFromCoplanarPoints(e,t,r){const o=Id.subVectors(r,t).cross(d1.subVectors(e,t)).normalize();return this.setFromNormalAndCoplanarPoint(o,e),this}copy(e){return this.normal.copy(e.normal),this.constant=e.constant,this}normalize(){const e=1/this.normal.length();return this.normal.multiplyScalar(e),this.constant*=e,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(e){return this.normal.dot(e)+this.constant}distanceToSphere(e){return this.distanceToPoint(e.center)-e.radius}projectPoint(e,t){return t.copy(e).addScaledVector(this.normal,-this.distanceToPoint(e))}intersectLine(e,t){const r=e.delta(Id),o=this.normal.dot(r);if(o===0)return this.distanceToPoint(e.start)===0?t.copy(e.start):null;const l=-(e.start.dot(this.normal)+this.constant)/o;return l<0||l>1?null:t.copy(e.start).addScaledVector(r,l)}intersectsLine(e){const t=this.distanceToPoint(e.start),r=this.distanceToPoint(e.end);return t<0&&r>0||r<0&&t>0}intersectsBox(e){return e.intersectsPlane(this)}intersectsSphere(e){return e.intersectsPlane(this)}coplanarPoint(e){return e.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(e,t){const r=t||h1.getNormalMatrix(e),o=this.coplanarPoint(Id).applyMatrix4(e),l=this.normal.applyMatrix3(r).normalize();return this.constant=-o.dot(l),this}translate(e){return this.constant-=e.dot(this.normal),this}equals(e){return e.normal.equals(this.normal)&&e.constant===this.constant}clone(){return new this.constructor().copy(this)}}const ns=new Tc,$l=new V;class tf{constructor(e=new Lr,t=new Lr,r=new Lr,o=new Lr,l=new Lr,d=new Lr){this.planes=[e,t,r,o,l,d]}set(e,t,r,o,l,d){const u=this.planes;return u[0].copy(e),u[1].copy(t),u[2].copy(r),u[3].copy(o),u[4].copy(l),u[5].copy(d),this}copy(e){const t=this.planes;for(let r=0;r<6;r++)t[r].copy(e.planes[r]);return this}setFromProjectionMatrix(e,t=tr){const r=this.planes,o=e.elements,l=o[0],d=o[1],u=o[2],h=o[3],g=o[4],v=o[5],_=o[6],y=o[7],M=o[8],E=o[9],w=o[10],S=o[11],p=o[12],N=o[13],C=o[14],T=o[15];if(r[0].setComponents(h-l,y-g,S-M,T-p).normalize(),r[1].setComponents(h+l,y+g,S+M,T+p).normalize(),r[2].setComponents(h+d,y+v,S+E,T+N).normalize(),r[3].setComponents(h-d,y-v,S-E,T-N).normalize(),r[4].setComponents(h-u,y-_,S-w,T-C).normalize(),t===tr)r[5].setComponents(h+u,y+_,S+w,T+C).normalize();else if(t===xc)r[5].setComponents(u,_,w,C).normalize();else throw new Error("THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: "+t);return this}intersectsObject(e){if(e.boundingSphere!==void 0)e.boundingSphere===null&&e.computeBoundingSphere(),ns.copy(e.boundingSphere).applyMatrix4(e.matrixWorld);else{const t=e.geometry;t.boundingSphere===null&&t.computeBoundingSphere(),ns.copy(t.boundingSphere).applyMatrix4(e.matrixWorld)}return this.intersectsSphere(ns)}intersectsSprite(e){return ns.center.set(0,0,0),ns.radius=.7071067811865476,ns.applyMatrix4(e.matrixWorld),this.intersectsSphere(ns)}intersectsSphere(e){const t=this.planes,r=e.center,o=-e.radius;for(let l=0;l<6;l++)if(t[l].distanceToPoint(r)<o)return!1;return!0}intersectsBox(e){const t=this.planes;for(let r=0;r<6;r++){const o=t[r];if($l.x=o.normal.x>0?e.max.x:e.min.x,$l.y=o.normal.y>0?e.max.y:e.min.y,$l.z=o.normal.z>0?e.max.z:e.min.z,o.distanceToPoint($l)<0)return!1}return!0}containsPoint(e){const t=this.planes;for(let r=0;r<6;r++)if(t[r].distanceToPoint(e)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}}function Yg(){let s=null,e=!1,t=null,r=null;function o(l,d){t(l,d),r=s.requestAnimationFrame(o)}return{start:function(){e!==!0&&t!==null&&(r=s.requestAnimationFrame(o),e=!0)},stop:function(){s.cancelAnimationFrame(r),e=!1},setAnimationLoop:function(l){t=l},setContext:function(l){s=l}}}function f1(s){const e=new WeakMap;function t(u,h){const g=u.array,v=u.usage,_=g.byteLength,y=s.createBuffer();s.bindBuffer(h,y),s.bufferData(h,g,v),u.onUploadCallback();let M;if(g instanceof Float32Array)M=s.FLOAT;else if(g instanceof Uint16Array)u.isFloat16BufferAttribute?M=s.HALF_FLOAT:M=s.UNSIGNED_SHORT;else if(g instanceof Int16Array)M=s.SHORT;else if(g instanceof Uint32Array)M=s.UNSIGNED_INT;else if(g instanceof Int32Array)M=s.INT;else if(g instanceof Int8Array)M=s.BYTE;else if(g instanceof Uint8Array)M=s.UNSIGNED_BYTE;else if(g instanceof Uint8ClampedArray)M=s.UNSIGNED_BYTE;else throw new Error("THREE.WebGLAttributes: Unsupported buffer data format: "+g);return{buffer:y,type:M,bytesPerElement:g.BYTES_PER_ELEMENT,version:u.version,size:_}}function r(u,h,g){const v=h.array,_=h.updateRanges;if(s.bindBuffer(g,u),_.length===0)s.bufferSubData(g,0,v);else{_.sort((M,E)=>M.start-E.start);let y=0;for(let M=1;M<_.length;M++){const E=_[y],w=_[M];w.start<=E.start+E.count+1?E.count=Math.max(E.count,w.start+w.count-E.start):(++y,_[y]=w)}_.length=y+1;for(let M=0,E=_.length;M<E;M++){const w=_[M];s.bufferSubData(g,w.start*v.BYTES_PER_ELEMENT,v,w.start,w.count)}h.clearUpdateRanges()}h.onUploadCallback()}function o(u){return u.isInterleavedBufferAttribute&&(u=u.data),e.get(u)}function l(u){u.isInterleavedBufferAttribute&&(u=u.data);const h=e.get(u);h&&(s.deleteBuffer(h.buffer),e.delete(u))}function d(u,h){if(u.isInterleavedBufferAttribute&&(u=u.data),u.isGLBufferAttribute){const v=e.get(u);(!v||v.version<u.version)&&e.set(u,{buffer:u.buffer,type:u.type,bytesPerElement:u.elementSize,version:u.version});return}const g=e.get(u);if(g===void 0)e.set(u,t(u,h));else if(g.version<u.version){if(g.size!==u.array.byteLength)throw new Error("THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.");r(g.buffer,u,h),g.version=u.version}}return{get:o,remove:l,update:d}}class fs extends An{constructor(e=1,t=1,r=1,o=1){super(),this.type="PlaneGeometry",this.parameters={width:e,height:t,widthSegments:r,heightSegments:o};const l=e/2,d=t/2,u=Math.floor(r),h=Math.floor(o),g=u+1,v=h+1,_=e/u,y=t/h,M=[],E=[],w=[],S=[];for(let p=0;p<v;p++){const N=p*y-d;for(let C=0;C<g;C++){const T=C*_-l;E.push(T,-N,0),w.push(0,0,1),S.push(C/u),S.push(1-p/h)}}for(let p=0;p<h;p++)for(let N=0;N<u;N++){const C=N+g*p,T=N+g*(p+1),B=N+1+g*(p+1),O=N+1+g*p;M.push(C,T,O),M.push(T,B,O)}this.setIndex(M),this.setAttribute("position",new nn(E,3)),this.setAttribute("normal",new nn(w,3)),this.setAttribute("uv",new nn(S,2))}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(e){return new fs(e.width,e.height,e.widthSegments,e.heightSegments)}}var p1=`#ifdef USE_ALPHAHASH
	if ( diffuseColor.a < getAlphaHashThreshold( vPosition ) ) discard;
#endif`,m1=`#ifdef USE_ALPHAHASH
	const float ALPHA_HASH_SCALE = 0.05;
	float hash2D( vec2 value ) {
		return fract( 1.0e4 * sin( 17.0 * value.x + 0.1 * value.y ) * ( 0.1 + abs( sin( 13.0 * value.y + value.x ) ) ) );
	}
	float hash3D( vec3 value ) {
		return hash2D( vec2( hash2D( value.xy ), value.z ) );
	}
	float getAlphaHashThreshold( vec3 position ) {
		float maxDeriv = max(
			length( dFdx( position.xyz ) ),
			length( dFdy( position.xyz ) )
		);
		float pixScale = 1.0 / ( ALPHA_HASH_SCALE * maxDeriv );
		vec2 pixScales = vec2(
			exp2( floor( log2( pixScale ) ) ),
			exp2( ceil( log2( pixScale ) ) )
		);
		vec2 alpha = vec2(
			hash3D( floor( pixScales.x * position.xyz ) ),
			hash3D( floor( pixScales.y * position.xyz ) )
		);
		float lerpFactor = fract( log2( pixScale ) );
		float x = ( 1.0 - lerpFactor ) * alpha.x + lerpFactor * alpha.y;
		float a = min( lerpFactor, 1.0 - lerpFactor );
		vec3 cases = vec3(
			x * x / ( 2.0 * a * ( 1.0 - a ) ),
			( x - 0.5 * a ) / ( 1.0 - a ),
			1.0 - ( ( 1.0 - x ) * ( 1.0 - x ) / ( 2.0 * a * ( 1.0 - a ) ) )
		);
		float threshold = ( x < ( 1.0 - a ) )
			? ( ( x < a ) ? cases.x : cases.y )
			: cases.z;
		return clamp( threshold , 1.0e-6, 1.0 );
	}
#endif`,g1=`#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).g;
#endif`,x1=`#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,v1=`#ifdef USE_ALPHATEST
	#ifdef ALPHA_TO_COVERAGE
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`,_1=`#ifdef USE_ALPHATEST
	uniform float alphaTest;
#endif`,y1=`#ifdef USE_AOMAP
	float ambientOcclusion = ( texture2D( aoMap, vAoMapUv ).r - 1.0 ) * aoMapIntensity + 1.0;
	reflectedLight.indirectDiffuse *= ambientOcclusion;
	#if defined( USE_CLEARCOAT ) 
		clearcoatSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_SHEEN ) 
		sheenSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD )
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		reflectedLight.indirectSpecular *= computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness );
	#endif
#endif`,S1=`#ifdef USE_AOMAP
	uniform sampler2D aoMap;
	uniform float aoMapIntensity;
#endif`,M1=`#ifdef USE_BATCHING
	#if ! defined( GL_ANGLE_multi_draw )
	#define gl_DrawID _gl_DrawID
	uniform int _gl_DrawID;
	#endif
	uniform highp sampler2D batchingTexture;
	uniform highp usampler2D batchingIdTexture;
	mat4 getBatchingMatrix( const in float i ) {
		int size = textureSize( batchingTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( batchingTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( batchingTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( batchingTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( batchingTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
	float getIndirectIndex( const in int i ) {
		int size = textureSize( batchingIdTexture, 0 ).x;
		int x = i % size;
		int y = i / size;
		return float( texelFetch( batchingIdTexture, ivec2( x, y ), 0 ).r );
	}
#endif
#ifdef USE_BATCHING_COLOR
	uniform sampler2D batchingColorTexture;
	vec3 getBatchingColor( const in float i ) {
		int size = textureSize( batchingColorTexture, 0 ).x;
		int j = int( i );
		int x = j % size;
		int y = j / size;
		return texelFetch( batchingColorTexture, ivec2( x, y ), 0 ).rgb;
	}
#endif`,E1=`#ifdef USE_BATCHING
	mat4 batchingMatrix = getBatchingMatrix( getIndirectIndex( gl_DrawID ) );
#endif`,w1=`vec3 transformed = vec3( position );
#ifdef USE_ALPHAHASH
	vPosition = vec3( position );
#endif`,b1=`vec3 objectNormal = vec3( normal );
#ifdef USE_TANGENT
	vec3 objectTangent = vec3( tangent.xyz );
#endif`,T1=`float G_BlinnPhong_Implicit( ) {
	return 0.25;
}
float D_BlinnPhong( const in float shininess, const in float dotNH ) {
	return RECIPROCAL_PI * ( shininess * 0.5 + 1.0 ) * pow( dotNH, shininess );
}
vec3 BRDF_BlinnPhong( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in vec3 specularColor, const in float shininess ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( specularColor, 1.0, dotVH );
	float G = G_BlinnPhong_Implicit( );
	float D = D_BlinnPhong( shininess, dotNH );
	return F * ( G * D );
} // validated`,A1=`#ifdef USE_IRIDESCENCE
	const mat3 XYZ_TO_REC709 = mat3(
		 3.2404542, -0.9692660,  0.0556434,
		-1.5371385,  1.8760108, -0.2040259,
		-0.4985314,  0.0415560,  1.0572252
	);
	vec3 Fresnel0ToIor( vec3 fresnel0 ) {
		vec3 sqrtF0 = sqrt( fresnel0 );
		return ( vec3( 1.0 ) + sqrtF0 ) / ( vec3( 1.0 ) - sqrtF0 );
	}
	vec3 IorToFresnel0( vec3 transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - vec3( incidentIor ) ) / ( transmittedIor + vec3( incidentIor ) ) );
	}
	float IorToFresnel0( float transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - incidentIor ) / ( transmittedIor + incidentIor ));
	}
	vec3 evalSensitivity( float OPD, vec3 shift ) {
		float phase = 2.0 * PI * OPD * 1.0e-9;
		vec3 val = vec3( 5.4856e-13, 4.4201e-13, 5.2481e-13 );
		vec3 pos = vec3( 1.6810e+06, 1.7953e+06, 2.2084e+06 );
		vec3 var = vec3( 4.3278e+09, 9.3046e+09, 6.6121e+09 );
		vec3 xyz = val * sqrt( 2.0 * PI * var ) * cos( pos * phase + shift ) * exp( - pow2( phase ) * var );
		xyz.x += 9.7470e-14 * sqrt( 2.0 * PI * 4.5282e+09 ) * cos( 2.2399e+06 * phase + shift[ 0 ] ) * exp( - 4.5282e+09 * pow2( phase ) );
		xyz /= 1.0685e-7;
		vec3 rgb = XYZ_TO_REC709 * xyz;
		return rgb;
	}
	vec3 evalIridescence( float outsideIOR, float eta2, float cosTheta1, float thinFilmThickness, vec3 baseF0 ) {
		vec3 I;
		float iridescenceIOR = mix( outsideIOR, eta2, smoothstep( 0.0, 0.03, thinFilmThickness ) );
		float sinTheta2Sq = pow2( outsideIOR / iridescenceIOR ) * ( 1.0 - pow2( cosTheta1 ) );
		float cosTheta2Sq = 1.0 - sinTheta2Sq;
		if ( cosTheta2Sq < 0.0 ) {
			return vec3( 1.0 );
		}
		float cosTheta2 = sqrt( cosTheta2Sq );
		float R0 = IorToFresnel0( iridescenceIOR, outsideIOR );
		float R12 = F_Schlick( R0, 1.0, cosTheta1 );
		float T121 = 1.0 - R12;
		float phi12 = 0.0;
		if ( iridescenceIOR < outsideIOR ) phi12 = PI;
		float phi21 = PI - phi12;
		vec3 baseIOR = Fresnel0ToIor( clamp( baseF0, 0.0, 0.9999 ) );		vec3 R1 = IorToFresnel0( baseIOR, iridescenceIOR );
		vec3 R23 = F_Schlick( R1, 1.0, cosTheta2 );
		vec3 phi23 = vec3( 0.0 );
		if ( baseIOR[ 0 ] < iridescenceIOR ) phi23[ 0 ] = PI;
		if ( baseIOR[ 1 ] < iridescenceIOR ) phi23[ 1 ] = PI;
		if ( baseIOR[ 2 ] < iridescenceIOR ) phi23[ 2 ] = PI;
		float OPD = 2.0 * iridescenceIOR * thinFilmThickness * cosTheta2;
		vec3 phi = vec3( phi21 ) + phi23;
		vec3 R123 = clamp( R12 * R23, 1e-5, 0.9999 );
		vec3 r123 = sqrt( R123 );
		vec3 Rs = pow2( T121 ) * R23 / ( vec3( 1.0 ) - R123 );
		vec3 C0 = R12 + Rs;
		I = C0;
		vec3 Cm = Rs - T121;
		for ( int m = 1; m <= 2; ++ m ) {
			Cm *= r123;
			vec3 Sm = 2.0 * evalSensitivity( float( m ) * OPD, float( m ) * phi );
			I += Cm * Sm;
		}
		return max( I, vec3( 0.0 ) );
	}
#endif`,C1=`#ifdef USE_BUMPMAP
	uniform sampler2D bumpMap;
	uniform float bumpScale;
	vec2 dHdxy_fwd() {
		vec2 dSTdx = dFdx( vBumpMapUv );
		vec2 dSTdy = dFdy( vBumpMapUv );
		float Hll = bumpScale * texture2D( bumpMap, vBumpMapUv ).x;
		float dBx = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdx ).x - Hll;
		float dBy = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdy ).x - Hll;
		return vec2( dBx, dBy );
	}
	vec3 perturbNormalArb( vec3 surf_pos, vec3 surf_norm, vec2 dHdxy, float faceDirection ) {
		vec3 vSigmaX = normalize( dFdx( surf_pos.xyz ) );
		vec3 vSigmaY = normalize( dFdy( surf_pos.xyz ) );
		vec3 vN = surf_norm;
		vec3 R1 = cross( vSigmaY, vN );
		vec3 R2 = cross( vN, vSigmaX );
		float fDet = dot( vSigmaX, R1 ) * faceDirection;
		vec3 vGrad = sign( fDet ) * ( dHdxy.x * R1 + dHdxy.y * R2 );
		return normalize( abs( fDet ) * surf_norm - vGrad );
	}
#endif`,R1=`#if NUM_CLIPPING_PLANES > 0
	vec4 plane;
	#ifdef ALPHA_TO_COVERAGE
		float distanceToPlane, distanceGradient;
		float clipOpacity = 1.0;
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
			distanceGradient = fwidth( distanceToPlane ) / 2.0;
			clipOpacity *= smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			if ( clipOpacity == 0.0 ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			float unionClipOpacity = 1.0;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
				distanceGradient = fwidth( distanceToPlane ) / 2.0;
				unionClipOpacity *= 1.0 - smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			}
			#pragma unroll_loop_end
			clipOpacity *= 1.0 - unionClipOpacity;
		#endif
		diffuseColor.a *= clipOpacity;
		if ( diffuseColor.a == 0.0 ) discard;
	#else
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			if ( dot( vClipPosition, plane.xyz ) > plane.w ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			bool clipped = true;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				clipped = ( dot( vClipPosition, plane.xyz ) > plane.w ) && clipped;
			}
			#pragma unroll_loop_end
			if ( clipped ) discard;
		#endif
	#endif
#endif`,N1=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
	uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];
#endif`,P1=`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
#endif`,L1=`#if NUM_CLIPPING_PLANES > 0
	vClipPosition = - mvPosition.xyz;
#endif`,D1=`#if defined( USE_COLOR_ALPHA )
	diffuseColor *= vColor;
#elif defined( USE_COLOR )
	diffuseColor.rgb *= vColor;
#endif`,I1=`#if defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#elif defined( USE_COLOR )
	varying vec3 vColor;
#endif`,U1=`#if defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#elif defined( USE_COLOR ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	varying vec3 vColor;
#endif`,O1=`#if defined( USE_COLOR_ALPHA )
	vColor = vec4( 1.0 );
#elif defined( USE_COLOR ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	vColor = vec3( 1.0 );
#endif
#ifdef USE_COLOR
	vColor *= color;
#endif
#ifdef USE_INSTANCING_COLOR
	vColor.xyz *= instanceColor.xyz;
#endif
#ifdef USE_BATCHING_COLOR
	vec3 batchingColor = getBatchingColor( getIndirectIndex( gl_DrawID ) );
	vColor.xyz *= batchingColor.xyz;
#endif`,k1=`#define PI 3.141592653589793
#define PI2 6.283185307179586
#define PI_HALF 1.5707963267948966
#define RECIPROCAL_PI 0.3183098861837907
#define RECIPROCAL_PI2 0.15915494309189535
#define EPSILON 1e-6
#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
#define whiteComplement( a ) ( 1.0 - saturate( a ) )
float pow2( const in float x ) { return x*x; }
vec3 pow2( const in vec3 x ) { return x*x; }
float pow3( const in float x ) { return x*x*x; }
float pow4( const in float x ) { float x2 = x*x; return x2*x2; }
float max3( const in vec3 v ) { return max( max( v.x, v.y ), v.z ); }
float average( const in vec3 v ) { return dot( v, vec3( 0.3333333 ) ); }
highp float rand( const in vec2 uv ) {
	const highp float a = 12.9898, b = 78.233, c = 43758.5453;
	highp float dt = dot( uv.xy, vec2( a,b ) ), sn = mod( dt, PI );
	return fract( sin( sn ) * c );
}
#ifdef HIGH_PRECISION
	float precisionSafeLength( vec3 v ) { return length( v ); }
#else
	float precisionSafeLength( vec3 v ) {
		float maxComponent = max3( abs( v ) );
		return length( v / maxComponent ) * maxComponent;
	}
#endif
struct IncidentLight {
	vec3 color;
	vec3 direction;
	bool visible;
};
struct ReflectedLight {
	vec3 directDiffuse;
	vec3 directSpecular;
	vec3 indirectDiffuse;
	vec3 indirectSpecular;
};
#ifdef USE_ALPHAHASH
	varying vec3 vPosition;
#endif
vec3 transformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );
}
vec3 inverseTransformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( vec4( dir, 0.0 ) * matrix ).xyz );
}
mat3 transposeMat3( const in mat3 m ) {
	mat3 tmp;
	tmp[ 0 ] = vec3( m[ 0 ].x, m[ 1 ].x, m[ 2 ].x );
	tmp[ 1 ] = vec3( m[ 0 ].y, m[ 1 ].y, m[ 2 ].y );
	tmp[ 2 ] = vec3( m[ 0 ].z, m[ 1 ].z, m[ 2 ].z );
	return tmp;
}
bool isPerspectiveMatrix( mat4 m ) {
	return m[ 2 ][ 3 ] == - 1.0;
}
vec2 equirectUv( in vec3 dir ) {
	float u = atan( dir.z, dir.x ) * RECIPROCAL_PI2 + 0.5;
	float v = asin( clamp( dir.y, - 1.0, 1.0 ) ) * RECIPROCAL_PI + 0.5;
	return vec2( u, v );
}
vec3 BRDF_Lambert( const in vec3 diffuseColor ) {
	return RECIPROCAL_PI * diffuseColor;
}
vec3 F_Schlick( const in vec3 f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
}
float F_Schlick( const in float f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
} // validated`,F1=`#ifdef ENVMAP_TYPE_CUBE_UV
	#define cubeUV_minMipLevel 4.0
	#define cubeUV_minTileSize 16.0
	float getFace( vec3 direction ) {
		vec3 absDirection = abs( direction );
		float face = - 1.0;
		if ( absDirection.x > absDirection.z ) {
			if ( absDirection.x > absDirection.y )
				face = direction.x > 0.0 ? 0.0 : 3.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		} else {
			if ( absDirection.z > absDirection.y )
				face = direction.z > 0.0 ? 2.0 : 5.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		}
		return face;
	}
	vec2 getUV( vec3 direction, float face ) {
		vec2 uv;
		if ( face == 0.0 ) {
			uv = vec2( direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 1.0 ) {
			uv = vec2( - direction.x, - direction.z ) / abs( direction.y );
		} else if ( face == 2.0 ) {
			uv = vec2( - direction.x, direction.y ) / abs( direction.z );
		} else if ( face == 3.0 ) {
			uv = vec2( - direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 4.0 ) {
			uv = vec2( - direction.x, direction.z ) / abs( direction.y );
		} else {
			uv = vec2( direction.x, direction.y ) / abs( direction.z );
		}
		return 0.5 * ( uv + 1.0 );
	}
	vec3 bilinearCubeUV( sampler2D envMap, vec3 direction, float mipInt ) {
		float face = getFace( direction );
		float filterInt = max( cubeUV_minMipLevel - mipInt, 0.0 );
		mipInt = max( mipInt, cubeUV_minMipLevel );
		float faceSize = exp2( mipInt );
		highp vec2 uv = getUV( direction, face ) * ( faceSize - 2.0 ) + 1.0;
		if ( face > 2.0 ) {
			uv.y += faceSize;
			face -= 3.0;
		}
		uv.x += face * faceSize;
		uv.x += filterInt * 3.0 * cubeUV_minTileSize;
		uv.y += 4.0 * ( exp2( CUBEUV_MAX_MIP ) - faceSize );
		uv.x *= CUBEUV_TEXEL_WIDTH;
		uv.y *= CUBEUV_TEXEL_HEIGHT;
		#ifdef texture2DGradEXT
			return texture2DGradEXT( envMap, uv, vec2( 0.0 ), vec2( 0.0 ) ).rgb;
		#else
			return texture2D( envMap, uv ).rgb;
		#endif
	}
	#define cubeUV_r0 1.0
	#define cubeUV_m0 - 2.0
	#define cubeUV_r1 0.8
	#define cubeUV_m1 - 1.0
	#define cubeUV_r4 0.4
	#define cubeUV_m4 2.0
	#define cubeUV_r5 0.305
	#define cubeUV_m5 3.0
	#define cubeUV_r6 0.21
	#define cubeUV_m6 4.0
	float roughnessToMip( float roughness ) {
		float mip = 0.0;
		if ( roughness >= cubeUV_r1 ) {
			mip = ( cubeUV_r0 - roughness ) * ( cubeUV_m1 - cubeUV_m0 ) / ( cubeUV_r0 - cubeUV_r1 ) + cubeUV_m0;
		} else if ( roughness >= cubeUV_r4 ) {
			mip = ( cubeUV_r1 - roughness ) * ( cubeUV_m4 - cubeUV_m1 ) / ( cubeUV_r1 - cubeUV_r4 ) + cubeUV_m1;
		} else if ( roughness >= cubeUV_r5 ) {
			mip = ( cubeUV_r4 - roughness ) * ( cubeUV_m5 - cubeUV_m4 ) / ( cubeUV_r4 - cubeUV_r5 ) + cubeUV_m4;
		} else if ( roughness >= cubeUV_r6 ) {
			mip = ( cubeUV_r5 - roughness ) * ( cubeUV_m6 - cubeUV_m5 ) / ( cubeUV_r5 - cubeUV_r6 ) + cubeUV_m5;
		} else {
			mip = - 2.0 * log2( 1.16 * roughness );		}
		return mip;
	}
	vec4 textureCubeUV( sampler2D envMap, vec3 sampleDir, float roughness ) {
		float mip = clamp( roughnessToMip( roughness ), cubeUV_m0, CUBEUV_MAX_MIP );
		float mipF = fract( mip );
		float mipInt = floor( mip );
		vec3 color0 = bilinearCubeUV( envMap, sampleDir, mipInt );
		if ( mipF == 0.0 ) {
			return vec4( color0, 1.0 );
		} else {
			vec3 color1 = bilinearCubeUV( envMap, sampleDir, mipInt + 1.0 );
			return vec4( mix( color0, color1, mipF ), 1.0 );
		}
	}
#endif`,z1=`vec3 transformedNormal = objectNormal;
#ifdef USE_TANGENT
	vec3 transformedTangent = objectTangent;
#endif
#ifdef USE_BATCHING
	mat3 bm = mat3( batchingMatrix );
	transformedNormal /= vec3( dot( bm[ 0 ], bm[ 0 ] ), dot( bm[ 1 ], bm[ 1 ] ), dot( bm[ 2 ], bm[ 2 ] ) );
	transformedNormal = bm * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = bm * transformedTangent;
	#endif
#endif
#ifdef USE_INSTANCING
	mat3 im = mat3( instanceMatrix );
	transformedNormal /= vec3( dot( im[ 0 ], im[ 0 ] ), dot( im[ 1 ], im[ 1 ] ), dot( im[ 2 ], im[ 2 ] ) );
	transformedNormal = im * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = im * transformedTangent;
	#endif
#endif
transformedNormal = normalMatrix * transformedNormal;
#ifdef FLIP_SIDED
	transformedNormal = - transformedNormal;
#endif
#ifdef USE_TANGENT
	transformedTangent = ( modelViewMatrix * vec4( transformedTangent, 0.0 ) ).xyz;
	#ifdef FLIP_SIDED
		transformedTangent = - transformedTangent;
	#endif
#endif`,B1=`#ifdef USE_DISPLACEMENTMAP
	uniform sampler2D displacementMap;
	uniform float displacementScale;
	uniform float displacementBias;
#endif`,H1=`#ifdef USE_DISPLACEMENTMAP
	transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );
#endif`,j1=`#ifdef USE_EMISSIVEMAP
	vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
	#ifdef DECODE_VIDEO_TEXTURE_EMISSIVE
		emissiveColor = sRGBTransferEOTF( emissiveColor );
	#endif
	totalEmissiveRadiance *= emissiveColor.rgb;
#endif`,V1=`#ifdef USE_EMISSIVEMAP
	uniform sampler2D emissiveMap;
#endif`,G1="gl_FragColor = linearToOutputTexel( gl_FragColor );",W1=`vec4 LinearTransferOETF( in vec4 value ) {
	return value;
}
vec4 sRGBTransferEOTF( in vec4 value ) {
	return vec4( mix( pow( value.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), value.rgb * 0.0773993808, vec3( lessThanEqual( value.rgb, vec3( 0.04045 ) ) ) ), value.a );
}
vec4 sRGBTransferOETF( in vec4 value ) {
	return vec4( mix( pow( value.rgb, vec3( 0.41666 ) ) * 1.055 - vec3( 0.055 ), value.rgb * 12.92, vec3( lessThanEqual( value.rgb, vec3( 0.0031308 ) ) ) ), value.a );
}`,X1=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vec3 cameraToFrag;
		if ( isOrthographic ) {
			cameraToFrag = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToFrag = normalize( vWorldPosition - cameraPosition );
		}
		vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vec3 reflectVec = reflect( cameraToFrag, worldNormal );
		#else
			vec3 reflectVec = refract( cameraToFrag, worldNormal, refractionRatio );
		#endif
	#else
		vec3 reflectVec = vReflect;
	#endif
	#ifdef ENVMAP_TYPE_CUBE
		vec4 envColor = textureCube( envMap, envMapRotation * vec3( flipEnvMap * reflectVec.x, reflectVec.yz ) );
	#else
		vec4 envColor = vec4( 0.0 );
	#endif
	#ifdef ENVMAP_BLENDING_MULTIPLY
		outgoingLight = mix( outgoingLight, outgoingLight * envColor.xyz, specularStrength * reflectivity );
	#elif defined( ENVMAP_BLENDING_MIX )
		outgoingLight = mix( outgoingLight, envColor.xyz, specularStrength * reflectivity );
	#elif defined( ENVMAP_BLENDING_ADD )
		outgoingLight += envColor.xyz * specularStrength * reflectivity;
	#endif
#endif`,Y1=`#ifdef USE_ENVMAP
	uniform float envMapIntensity;
	uniform float flipEnvMap;
	uniform mat3 envMapRotation;
	#ifdef ENVMAP_TYPE_CUBE
		uniform samplerCube envMap;
	#else
		uniform sampler2D envMap;
	#endif
	
#endif`,$1=`#ifdef USE_ENVMAP
	uniform float reflectivity;
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		varying vec3 vWorldPosition;
		uniform float refractionRatio;
	#else
		varying vec3 vReflect;
	#endif
#endif`,q1=`#ifdef USE_ENVMAP
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		
		varying vec3 vWorldPosition;
	#else
		varying vec3 vReflect;
		uniform float refractionRatio;
	#endif
#endif`,K1=`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vWorldPosition = worldPosition.xyz;
	#else
		vec3 cameraToVertex;
		if ( isOrthographic ) {
			cameraToVertex = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToVertex = normalize( worldPosition.xyz - cameraPosition );
		}
		vec3 worldNormal = inverseTransformDirection( transformedNormal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vReflect = reflect( cameraToVertex, worldNormal );
		#else
			vReflect = refract( cameraToVertex, worldNormal, refractionRatio );
		#endif
	#endif
#endif`,Z1=`#ifdef USE_FOG
	vFogDepth = - mvPosition.z;
#endif`,J1=`#ifdef USE_FOG
	varying float vFogDepth;
#endif`,Q1=`#ifdef USE_FOG
	#ifdef FOG_EXP2
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
	#else
		float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
	#endif
	gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`,eS=`#ifdef USE_FOG
	uniform vec3 fogColor;
	varying float vFogDepth;
	#ifdef FOG_EXP2
		uniform float fogDensity;
	#else
		uniform float fogNear;
		uniform float fogFar;
	#endif
#endif`,tS=`#ifdef USE_GRADIENTMAP
	uniform sampler2D gradientMap;
#endif
vec3 getGradientIrradiance( vec3 normal, vec3 lightDirection ) {
	float dotNL = dot( normal, lightDirection );
	vec2 coord = vec2( dotNL * 0.5 + 0.5, 0.0 );
	#ifdef USE_GRADIENTMAP
		return vec3( texture2D( gradientMap, coord ).r );
	#else
		vec2 fw = fwidth( coord ) * 0.5;
		return mix( vec3( 0.7 ), vec3( 1.0 ), smoothstep( 0.7 - fw.x, 0.7 + fw.x, coord.x ) );
	#endif
}`,nS=`#ifdef USE_LIGHTMAP
	uniform sampler2D lightMap;
	uniform float lightMapIntensity;
#endif`,iS=`LambertMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularStrength = specularStrength;`,rS=`varying vec3 vViewPosition;
struct LambertMaterial {
	vec3 diffuseColor;
	float specularStrength;
};
void RE_Direct_Lambert( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Lambert( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Lambert
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Lambert`,sS=`uniform bool receiveShadow;
uniform vec3 ambientLightColor;
#if defined( USE_LIGHT_PROBES )
	uniform vec3 lightProbe[ 9 ];
#endif
vec3 shGetIrradianceAt( in vec3 normal, in vec3 shCoefficients[ 9 ] ) {
	float x = normal.x, y = normal.y, z = normal.z;
	vec3 result = shCoefficients[ 0 ] * 0.886227;
	result += shCoefficients[ 1 ] * 2.0 * 0.511664 * y;
	result += shCoefficients[ 2 ] * 2.0 * 0.511664 * z;
	result += shCoefficients[ 3 ] * 2.0 * 0.511664 * x;
	result += shCoefficients[ 4 ] * 2.0 * 0.429043 * x * y;
	result += shCoefficients[ 5 ] * 2.0 * 0.429043 * y * z;
	result += shCoefficients[ 6 ] * ( 0.743125 * z * z - 0.247708 );
	result += shCoefficients[ 7 ] * 2.0 * 0.429043 * x * z;
	result += shCoefficients[ 8 ] * 0.429043 * ( x * x - y * y );
	return result;
}
vec3 getLightProbeIrradiance( const in vec3 lightProbe[ 9 ], const in vec3 normal ) {
	vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
	vec3 irradiance = shGetIrradianceAt( worldNormal, lightProbe );
	return irradiance;
}
vec3 getAmbientLightIrradiance( const in vec3 ambientLightColor ) {
	vec3 irradiance = ambientLightColor;
	return irradiance;
}
float getDistanceAttenuation( const in float lightDistance, const in float cutoffDistance, const in float decayExponent ) {
	float distanceFalloff = 1.0 / max( pow( lightDistance, decayExponent ), 0.01 );
	if ( cutoffDistance > 0.0 ) {
		distanceFalloff *= pow2( saturate( 1.0 - pow4( lightDistance / cutoffDistance ) ) );
	}
	return distanceFalloff;
}
float getSpotAttenuation( const in float coneCosine, const in float penumbraCosine, const in float angleCosine ) {
	return smoothstep( coneCosine, penumbraCosine, angleCosine );
}
#if NUM_DIR_LIGHTS > 0
	struct DirectionalLight {
		vec3 direction;
		vec3 color;
	};
	uniform DirectionalLight directionalLights[ NUM_DIR_LIGHTS ];
	void getDirectionalLightInfo( const in DirectionalLight directionalLight, out IncidentLight light ) {
		light.color = directionalLight.color;
		light.direction = directionalLight.direction;
		light.visible = true;
	}
#endif
#if NUM_POINT_LIGHTS > 0
	struct PointLight {
		vec3 position;
		vec3 color;
		float distance;
		float decay;
	};
	uniform PointLight pointLights[ NUM_POINT_LIGHTS ];
	void getPointLightInfo( const in PointLight pointLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = pointLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float lightDistance = length( lVector );
		light.color = pointLight.color;
		light.color *= getDistanceAttenuation( lightDistance, pointLight.distance, pointLight.decay );
		light.visible = ( light.color != vec3( 0.0 ) );
	}
#endif
#if NUM_SPOT_LIGHTS > 0
	struct SpotLight {
		vec3 position;
		vec3 direction;
		vec3 color;
		float distance;
		float decay;
		float coneCos;
		float penumbraCos;
	};
	uniform SpotLight spotLights[ NUM_SPOT_LIGHTS ];
	void getSpotLightInfo( const in SpotLight spotLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = spotLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float angleCos = dot( light.direction, spotLight.direction );
		float spotAttenuation = getSpotAttenuation( spotLight.coneCos, spotLight.penumbraCos, angleCos );
		if ( spotAttenuation > 0.0 ) {
			float lightDistance = length( lVector );
			light.color = spotLight.color * spotAttenuation;
			light.color *= getDistanceAttenuation( lightDistance, spotLight.distance, spotLight.decay );
			light.visible = ( light.color != vec3( 0.0 ) );
		} else {
			light.color = vec3( 0.0 );
			light.visible = false;
		}
	}
#endif
#if NUM_RECT_AREA_LIGHTS > 0
	struct RectAreaLight {
		vec3 color;
		vec3 position;
		vec3 halfWidth;
		vec3 halfHeight;
	};
	uniform sampler2D ltc_1;	uniform sampler2D ltc_2;
	uniform RectAreaLight rectAreaLights[ NUM_RECT_AREA_LIGHTS ];
#endif
#if NUM_HEMI_LIGHTS > 0
	struct HemisphereLight {
		vec3 direction;
		vec3 skyColor;
		vec3 groundColor;
	};
	uniform HemisphereLight hemisphereLights[ NUM_HEMI_LIGHTS ];
	vec3 getHemisphereLightIrradiance( const in HemisphereLight hemiLight, const in vec3 normal ) {
		float dotNL = dot( normal, hemiLight.direction );
		float hemiDiffuseWeight = 0.5 * dotNL + 0.5;
		vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );
		return irradiance;
	}
#endif`,oS=`#ifdef USE_ENVMAP
	vec3 getIBLIrradiance( const in vec3 normal ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 worldNormal = inverseTransformDirection( normal, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, envMapRotation * worldNormal, 1.0 );
			return PI * envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 reflectVec = reflect( - viewDir, normal );
			reflectVec = normalize( mix( reflectVec, normal, roughness * roughness) );
			reflectVec = inverseTransformDirection( reflectVec, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, envMapRotation * reflectVec, roughness );
			return envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	#ifdef USE_ANISOTROPY
		vec3 getIBLAnisotropyRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness, const in vec3 bitangent, const in float anisotropy ) {
			#ifdef ENVMAP_TYPE_CUBE_UV
				vec3 bentNormal = cross( bitangent, viewDir );
				bentNormal = normalize( cross( bentNormal, bitangent ) );
				bentNormal = normalize( mix( bentNormal, normal, pow2( pow2( 1.0 - anisotropy * ( 1.0 - roughness ) ) ) ) );
				return getIBLRadiance( viewDir, bentNormal, roughness );
			#else
				return vec3( 0.0 );
			#endif
		}
	#endif
#endif`,aS=`ToonMaterial material;
material.diffuseColor = diffuseColor.rgb;`,lS=`varying vec3 vViewPosition;
struct ToonMaterial {
	vec3 diffuseColor;
};
void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 irradiance = getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Toon
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon`,cS=`BlinnPhongMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularColor = specular;
material.specularShininess = shininess;
material.specularStrength = specularStrength;`,uS=`varying vec3 vViewPosition;
struct BlinnPhongMaterial {
	vec3 diffuseColor;
	vec3 specularColor;
	float specularShininess;
	float specularStrength;
};
void RE_Direct_BlinnPhong( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
	reflectedLight.directSpecular += irradiance * BRDF_BlinnPhong( directLight.direction, geometryViewDir, geometryNormal, material.specularColor, material.specularShininess ) * material.specularStrength;
}
void RE_IndirectDiffuse_BlinnPhong( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_BlinnPhong
#define RE_IndirectDiffuse		RE_IndirectDiffuse_BlinnPhong`,dS=`PhysicalMaterial material;
material.diffuseColor = diffuseColor.rgb * ( 1.0 - metalnessFactor );
vec3 dxy = max( abs( dFdx( nonPerturbedNormal ) ), abs( dFdy( nonPerturbedNormal ) ) );
float geometryRoughness = max( max( dxy.x, dxy.y ), dxy.z );
material.roughness = max( roughnessFactor, 0.0525 );material.roughness += geometryRoughness;
material.roughness = min( material.roughness, 1.0 );
#ifdef IOR
	material.ior = ior;
	#ifdef USE_SPECULAR
		float specularIntensityFactor = specularIntensity;
		vec3 specularColorFactor = specularColor;
		#ifdef USE_SPECULAR_COLORMAP
			specularColorFactor *= texture2D( specularColorMap, vSpecularColorMapUv ).rgb;
		#endif
		#ifdef USE_SPECULAR_INTENSITYMAP
			specularIntensityFactor *= texture2D( specularIntensityMap, vSpecularIntensityMapUv ).a;
		#endif
		material.specularF90 = mix( specularIntensityFactor, 1.0, metalnessFactor );
	#else
		float specularIntensityFactor = 1.0;
		vec3 specularColorFactor = vec3( 1.0 );
		material.specularF90 = 1.0;
	#endif
	material.specularColor = mix( min( pow2( ( material.ior - 1.0 ) / ( material.ior + 1.0 ) ) * specularColorFactor, vec3( 1.0 ) ) * specularIntensityFactor, diffuseColor.rgb, metalnessFactor );
#else
	material.specularColor = mix( vec3( 0.04 ), diffuseColor.rgb, metalnessFactor );
	material.specularF90 = 1.0;
#endif
#ifdef USE_CLEARCOAT
	material.clearcoat = clearcoat;
	material.clearcoatRoughness = clearcoatRoughness;
	material.clearcoatF0 = vec3( 0.04 );
	material.clearcoatF90 = 1.0;
	#ifdef USE_CLEARCOATMAP
		material.clearcoat *= texture2D( clearcoatMap, vClearcoatMapUv ).x;
	#endif
	#ifdef USE_CLEARCOAT_ROUGHNESSMAP
		material.clearcoatRoughness *= texture2D( clearcoatRoughnessMap, vClearcoatRoughnessMapUv ).y;
	#endif
	material.clearcoat = saturate( material.clearcoat );	material.clearcoatRoughness = max( material.clearcoatRoughness, 0.0525 );
	material.clearcoatRoughness += geometryRoughness;
	material.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );
#endif
#ifdef USE_DISPERSION
	material.dispersion = dispersion;
#endif
#ifdef USE_IRIDESCENCE
	material.iridescence = iridescence;
	material.iridescenceIOR = iridescenceIOR;
	#ifdef USE_IRIDESCENCEMAP
		material.iridescence *= texture2D( iridescenceMap, vIridescenceMapUv ).r;
	#endif
	#ifdef USE_IRIDESCENCE_THICKNESSMAP
		material.iridescenceThickness = (iridescenceThicknessMaximum - iridescenceThicknessMinimum) * texture2D( iridescenceThicknessMap, vIridescenceThicknessMapUv ).g + iridescenceThicknessMinimum;
	#else
		material.iridescenceThickness = iridescenceThicknessMaximum;
	#endif
#endif
#ifdef USE_SHEEN
	material.sheenColor = sheenColor;
	#ifdef USE_SHEEN_COLORMAP
		material.sheenColor *= texture2D( sheenColorMap, vSheenColorMapUv ).rgb;
	#endif
	material.sheenRoughness = clamp( sheenRoughness, 0.07, 1.0 );
	#ifdef USE_SHEEN_ROUGHNESSMAP
		material.sheenRoughness *= texture2D( sheenRoughnessMap, vSheenRoughnessMapUv ).a;
	#endif
#endif
#ifdef USE_ANISOTROPY
	#ifdef USE_ANISOTROPYMAP
		mat2 anisotropyMat = mat2( anisotropyVector.x, anisotropyVector.y, - anisotropyVector.y, anisotropyVector.x );
		vec3 anisotropyPolar = texture2D( anisotropyMap, vAnisotropyMapUv ).rgb;
		vec2 anisotropyV = anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b;
	#else
		vec2 anisotropyV = anisotropyVector;
	#endif
	material.anisotropy = length( anisotropyV );
	if( material.anisotropy == 0.0 ) {
		anisotropyV = vec2( 1.0, 0.0 );
	} else {
		anisotropyV /= material.anisotropy;
		material.anisotropy = saturate( material.anisotropy );
	}
	material.alphaT = mix( pow2( material.roughness ), 1.0, pow2( material.anisotropy ) );
	material.anisotropyT = tbn[ 0 ] * anisotropyV.x + tbn[ 1 ] * anisotropyV.y;
	material.anisotropyB = tbn[ 1 ] * anisotropyV.x - tbn[ 0 ] * anisotropyV.y;
#endif`,hS=`struct PhysicalMaterial {
	vec3 diffuseColor;
	float roughness;
	vec3 specularColor;
	float specularF90;
	float dispersion;
	#ifdef USE_CLEARCOAT
		float clearcoat;
		float clearcoatRoughness;
		vec3 clearcoatF0;
		float clearcoatF90;
	#endif
	#ifdef USE_IRIDESCENCE
		float iridescence;
		float iridescenceIOR;
		float iridescenceThickness;
		vec3 iridescenceFresnel;
		vec3 iridescenceF0;
	#endif
	#ifdef USE_SHEEN
		vec3 sheenColor;
		float sheenRoughness;
	#endif
	#ifdef IOR
		float ior;
	#endif
	#ifdef USE_TRANSMISSION
		float transmission;
		float transmissionAlpha;
		float thickness;
		float attenuationDistance;
		vec3 attenuationColor;
	#endif
	#ifdef USE_ANISOTROPY
		float anisotropy;
		float alphaT;
		vec3 anisotropyT;
		vec3 anisotropyB;
	#endif
};
vec3 clearcoatSpecularDirect = vec3( 0.0 );
vec3 clearcoatSpecularIndirect = vec3( 0.0 );
vec3 sheenSpecularDirect = vec3( 0.0 );
vec3 sheenSpecularIndirect = vec3(0.0 );
vec3 Schlick_to_F0( const in vec3 f, const in float f90, const in float dotVH ) {
    float x = clamp( 1.0 - dotVH, 0.0, 1.0 );
    float x2 = x * x;
    float x5 = clamp( x * x2 * x2, 0.0, 0.9999 );
    return ( f - vec3( f90 ) * x5 ) / ( 1.0 - x5 );
}
float V_GGX_SmithCorrelated( const in float alpha, const in float dotNL, const in float dotNV ) {
	float a2 = pow2( alpha );
	float gv = dotNL * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNV ) );
	float gl = dotNV * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNL ) );
	return 0.5 / max( gv + gl, EPSILON );
}
float D_GGX( const in float alpha, const in float dotNH ) {
	float a2 = pow2( alpha );
	float denom = pow2( dotNH ) * ( a2 - 1.0 ) + 1.0;
	return RECIPROCAL_PI * a2 / pow2( denom );
}
#ifdef USE_ANISOTROPY
	float V_GGX_SmithCorrelated_Anisotropic( const in float alphaT, const in float alphaB, const in float dotTV, const in float dotBV, const in float dotTL, const in float dotBL, const in float dotNV, const in float dotNL ) {
		float gv = dotNL * length( vec3( alphaT * dotTV, alphaB * dotBV, dotNV ) );
		float gl = dotNV * length( vec3( alphaT * dotTL, alphaB * dotBL, dotNL ) );
		float v = 0.5 / ( gv + gl );
		return saturate(v);
	}
	float D_GGX_Anisotropic( const in float alphaT, const in float alphaB, const in float dotNH, const in float dotTH, const in float dotBH ) {
		float a2 = alphaT * alphaB;
		highp vec3 v = vec3( alphaB * dotTH, alphaT * dotBH, a2 * dotNH );
		highp float v2 = dot( v, v );
		float w2 = a2 / v2;
		return RECIPROCAL_PI * a2 * pow2 ( w2 );
	}
#endif
#ifdef USE_CLEARCOAT
	vec3 BRDF_GGX_Clearcoat( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material) {
		vec3 f0 = material.clearcoatF0;
		float f90 = material.clearcoatF90;
		float roughness = material.clearcoatRoughness;
		float alpha = pow2( roughness );
		vec3 halfDir = normalize( lightDir + viewDir );
		float dotNL = saturate( dot( normal, lightDir ) );
		float dotNV = saturate( dot( normal, viewDir ) );
		float dotNH = saturate( dot( normal, halfDir ) );
		float dotVH = saturate( dot( viewDir, halfDir ) );
		vec3 F = F_Schlick( f0, f90, dotVH );
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
		return F * ( V * D );
	}
#endif
vec3 BRDF_GGX( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material ) {
	vec3 f0 = material.specularColor;
	float f90 = material.specularF90;
	float roughness = material.roughness;
	float alpha = pow2( roughness );
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( f0, f90, dotVH );
	#ifdef USE_IRIDESCENCE
		F = mix( F, material.iridescenceFresnel, material.iridescence );
	#endif
	#ifdef USE_ANISOTROPY
		float dotTL = dot( material.anisotropyT, lightDir );
		float dotTV = dot( material.anisotropyT, viewDir );
		float dotTH = dot( material.anisotropyT, halfDir );
		float dotBL = dot( material.anisotropyB, lightDir );
		float dotBV = dot( material.anisotropyB, viewDir );
		float dotBH = dot( material.anisotropyB, halfDir );
		float V = V_GGX_SmithCorrelated_Anisotropic( material.alphaT, alpha, dotTV, dotBV, dotTL, dotBL, dotNV, dotNL );
		float D = D_GGX_Anisotropic( material.alphaT, alpha, dotNH, dotTH, dotBH );
	#else
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
	#endif
	return F * ( V * D );
}
vec2 LTC_Uv( const in vec3 N, const in vec3 V, const in float roughness ) {
	const float LUT_SIZE = 64.0;
	const float LUT_SCALE = ( LUT_SIZE - 1.0 ) / LUT_SIZE;
	const float LUT_BIAS = 0.5 / LUT_SIZE;
	float dotNV = saturate( dot( N, V ) );
	vec2 uv = vec2( roughness, sqrt( 1.0 - dotNV ) );
	uv = uv * LUT_SCALE + LUT_BIAS;
	return uv;
}
float LTC_ClippedSphereFormFactor( const in vec3 f ) {
	float l = length( f );
	return max( ( l * l + f.z ) / ( l + 1.0 ), 0.0 );
}
vec3 LTC_EdgeVectorFormFactor( const in vec3 v1, const in vec3 v2 ) {
	float x = dot( v1, v2 );
	float y = abs( x );
	float a = 0.8543985 + ( 0.4965155 + 0.0145206 * y ) * y;
	float b = 3.4175940 + ( 4.1616724 + y ) * y;
	float v = a / b;
	float theta_sintheta = ( x > 0.0 ) ? v : 0.5 * inversesqrt( max( 1.0 - x * x, 1e-7 ) ) - v;
	return cross( v1, v2 ) * theta_sintheta;
}
vec3 LTC_Evaluate( const in vec3 N, const in vec3 V, const in vec3 P, const in mat3 mInv, const in vec3 rectCoords[ 4 ] ) {
	vec3 v1 = rectCoords[ 1 ] - rectCoords[ 0 ];
	vec3 v2 = rectCoords[ 3 ] - rectCoords[ 0 ];
	vec3 lightNormal = cross( v1, v2 );
	if( dot( lightNormal, P - rectCoords[ 0 ] ) < 0.0 ) return vec3( 0.0 );
	vec3 T1, T2;
	T1 = normalize( V - N * dot( V, N ) );
	T2 = - cross( N, T1 );
	mat3 mat = mInv * transposeMat3( mat3( T1, T2, N ) );
	vec3 coords[ 4 ];
	coords[ 0 ] = mat * ( rectCoords[ 0 ] - P );
	coords[ 1 ] = mat * ( rectCoords[ 1 ] - P );
	coords[ 2 ] = mat * ( rectCoords[ 2 ] - P );
	coords[ 3 ] = mat * ( rectCoords[ 3 ] - P );
	coords[ 0 ] = normalize( coords[ 0 ] );
	coords[ 1 ] = normalize( coords[ 1 ] );
	coords[ 2 ] = normalize( coords[ 2 ] );
	coords[ 3 ] = normalize( coords[ 3 ] );
	vec3 vectorFormFactor = vec3( 0.0 );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 0 ], coords[ 1 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 1 ], coords[ 2 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 2 ], coords[ 3 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 3 ], coords[ 0 ] );
	float result = LTC_ClippedSphereFormFactor( vectorFormFactor );
	return vec3( result );
}
#if defined( USE_SHEEN )
float D_Charlie( float roughness, float dotNH ) {
	float alpha = pow2( roughness );
	float invAlpha = 1.0 / alpha;
	float cos2h = dotNH * dotNH;
	float sin2h = max( 1.0 - cos2h, 0.0078125 );
	return ( 2.0 + invAlpha ) * pow( sin2h, invAlpha * 0.5 ) / ( 2.0 * PI );
}
float V_Neubelt( float dotNV, float dotNL ) {
	return saturate( 1.0 / ( 4.0 * ( dotNL + dotNV - dotNL * dotNV ) ) );
}
vec3 BRDF_Sheen( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, vec3 sheenColor, const in float sheenRoughness ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float D = D_Charlie( sheenRoughness, dotNH );
	float V = V_Neubelt( dotNV, dotNL );
	return sheenColor * ( D * V );
}
#endif
float IBLSheenBRDF( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	float r2 = roughness * roughness;
	float a = roughness < 0.25 ? -339.2 * r2 + 161.4 * roughness - 25.9 : -8.48 * r2 + 14.3 * roughness - 9.95;
	float b = roughness < 0.25 ? 44.0 * r2 - 23.7 * roughness + 3.26 : 1.97 * r2 - 3.27 * roughness + 0.72;
	float DG = exp( a * dotNV + b ) + ( roughness < 0.25 ? 0.0 : 0.1 * ( roughness - 0.25 ) );
	return saturate( DG * RECIPROCAL_PI );
}
vec2 DFGApprox( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	const vec4 c0 = vec4( - 1, - 0.0275, - 0.572, 0.022 );
	const vec4 c1 = vec4( 1, 0.0425, 1.04, - 0.04 );
	vec4 r = roughness * c0 + c1;
	float a004 = min( r.x * r.x, exp2( - 9.28 * dotNV ) ) * r.x + r.y;
	vec2 fab = vec2( - 1.04, 1.04 ) * a004 + r.zw;
	return fab;
}
vec3 EnvironmentBRDF( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness ) {
	vec2 fab = DFGApprox( normal, viewDir, roughness );
	return specularColor * fab.x + specularF90 * fab.y;
}
#ifdef USE_IRIDESCENCE
void computeMultiscatteringIridescence( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float iridescence, const in vec3 iridescenceF0, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#else
void computeMultiscattering( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#endif
	vec2 fab = DFGApprox( normal, viewDir, roughness );
	#ifdef USE_IRIDESCENCE
		vec3 Fr = mix( specularColor, iridescenceF0, iridescence );
	#else
		vec3 Fr = specularColor;
	#endif
	vec3 FssEss = Fr * fab.x + specularF90 * fab.y;
	float Ess = fab.x + fab.y;
	float Ems = 1.0 - Ess;
	vec3 Favg = Fr + ( 1.0 - Fr ) * 0.047619;	vec3 Fms = FssEss * Favg / ( 1.0 - Ems * Favg );
	singleScatter += FssEss;
	multiScatter += Fms * Ems;
}
#if NUM_RECT_AREA_LIGHTS > 0
	void RE_Direct_RectArea_Physical( const in RectAreaLight rectAreaLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
		vec3 normal = geometryNormal;
		vec3 viewDir = geometryViewDir;
		vec3 position = geometryPosition;
		vec3 lightPos = rectAreaLight.position;
		vec3 halfWidth = rectAreaLight.halfWidth;
		vec3 halfHeight = rectAreaLight.halfHeight;
		vec3 lightColor = rectAreaLight.color;
		float roughness = material.roughness;
		vec3 rectCoords[ 4 ];
		rectCoords[ 0 ] = lightPos + halfWidth - halfHeight;		rectCoords[ 1 ] = lightPos - halfWidth - halfHeight;
		rectCoords[ 2 ] = lightPos - halfWidth + halfHeight;
		rectCoords[ 3 ] = lightPos + halfWidth + halfHeight;
		vec2 uv = LTC_Uv( normal, viewDir, roughness );
		vec4 t1 = texture2D( ltc_1, uv );
		vec4 t2 = texture2D( ltc_2, uv );
		mat3 mInv = mat3(
			vec3( t1.x, 0, t1.y ),
			vec3(    0, 1,    0 ),
			vec3( t1.z, 0, t1.w )
		);
		vec3 fresnel = ( material.specularColor * t2.x + ( vec3( 1.0 ) - material.specularColor ) * t2.y );
		reflectedLight.directSpecular += lightColor * fresnel * LTC_Evaluate( normal, viewDir, position, mInv, rectCoords );
		reflectedLight.directDiffuse += lightColor * material.diffuseColor * LTC_Evaluate( normal, viewDir, position, mat3( 1.0 ), rectCoords );
	}
#endif
void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	#ifdef USE_CLEARCOAT
		float dotNLcc = saturate( dot( geometryClearcoatNormal, directLight.direction ) );
		vec3 ccIrradiance = dotNLcc * directLight.color;
		clearcoatSpecularDirect += ccIrradiance * BRDF_GGX_Clearcoat( directLight.direction, geometryViewDir, geometryClearcoatNormal, material );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularDirect += irradiance * BRDF_Sheen( directLight.direction, geometryViewDir, geometryNormal, material.sheenColor, material.sheenRoughness );
	#endif
	reflectedLight.directSpecular += irradiance * BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectSpecular_Physical( const in vec3 radiance, const in vec3 irradiance, const in vec3 clearcoatRadiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect += clearcoatRadiance * EnvironmentBRDF( geometryClearcoatNormal, geometryViewDir, material.clearcoatF0, material.clearcoatF90, material.clearcoatRoughness );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularIndirect += irradiance * material.sheenColor * IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
	#endif
	vec3 singleScattering = vec3( 0.0 );
	vec3 multiScattering = vec3( 0.0 );
	vec3 cosineWeightedIrradiance = irradiance * RECIPROCAL_PI;
	#ifdef USE_IRIDESCENCE
		computeMultiscatteringIridescence( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.iridescence, material.iridescenceFresnel, material.roughness, singleScattering, multiScattering );
	#else
		computeMultiscattering( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.roughness, singleScattering, multiScattering );
	#endif
	vec3 totalScattering = singleScattering + multiScattering;
	vec3 diffuse = material.diffuseColor * ( 1.0 - max( max( totalScattering.r, totalScattering.g ), totalScattering.b ) );
	reflectedLight.indirectSpecular += radiance * singleScattering;
	reflectedLight.indirectSpecular += multiScattering * cosineWeightedIrradiance;
	reflectedLight.indirectDiffuse += diffuse * cosineWeightedIrradiance;
}
#define RE_Direct				RE_Direct_Physical
#define RE_Direct_RectArea		RE_Direct_RectArea_Physical
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Physical
#define RE_IndirectSpecular		RE_IndirectSpecular_Physical
float computeSpecularOcclusion( const in float dotNV, const in float ambientOcclusion, const in float roughness ) {
	return saturate( pow( dotNV + ambientOcclusion, exp2( - 16.0 * roughness - 1.0 ) ) - 1.0 + ambientOcclusion );
}`,fS=`
vec3 geometryPosition = - vViewPosition;
vec3 geometryNormal = normal;
vec3 geometryViewDir = ( isOrthographic ) ? vec3( 0, 0, 1 ) : normalize( vViewPosition );
vec3 geometryClearcoatNormal = vec3( 0.0 );
#ifdef USE_CLEARCOAT
	geometryClearcoatNormal = clearcoatNormal;
#endif
#ifdef USE_IRIDESCENCE
	float dotNVi = saturate( dot( normal, geometryViewDir ) );
	if ( material.iridescenceThickness == 0.0 ) {
		material.iridescence = 0.0;
	} else {
		material.iridescence = saturate( material.iridescence );
	}
	if ( material.iridescence > 0.0 ) {
		material.iridescenceFresnel = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.specularColor );
		material.iridescenceF0 = Schlick_to_F0( material.iridescenceFresnel, 1.0, dotNVi );
	}
#endif
IncidentLight directLight;
#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )
	PointLight pointLight;
	#if defined( USE_SHADOWMAP ) && NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHTS; i ++ ) {
		pointLight = pointLights[ i ];
		getPointLightInfo( pointLight, geometryPosition, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_POINT_LIGHT_SHADOWS )
		pointLightShadow = pointLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getPointShadow( pointShadowMap[ i ], pointLightShadow.shadowMapSize, pointLightShadow.shadowIntensity, pointLightShadow.shadowBias, pointLightShadow.shadowRadius, vPointShadowCoord[ i ], pointLightShadow.shadowCameraNear, pointLightShadow.shadowCameraFar ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_SPOT_LIGHTS > 0 ) && defined( RE_Direct )
	SpotLight spotLight;
	vec4 spotColor;
	vec3 spotLightCoord;
	bool inSpotLightMap;
	#if defined( USE_SHADOWMAP ) && NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHTS; i ++ ) {
		spotLight = spotLights[ i ];
		getSpotLightInfo( spotLight, geometryPosition, directLight );
		#if ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#define SPOT_LIGHT_MAP_INDEX UNROLLED_LOOP_INDEX
		#elif ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		#define SPOT_LIGHT_MAP_INDEX NUM_SPOT_LIGHT_MAPS
		#else
		#define SPOT_LIGHT_MAP_INDEX ( UNROLLED_LOOP_INDEX - NUM_SPOT_LIGHT_SHADOWS + NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#endif
		#if ( SPOT_LIGHT_MAP_INDEX < NUM_SPOT_LIGHT_MAPS )
			spotLightCoord = vSpotLightCoord[ i ].xyz / vSpotLightCoord[ i ].w;
			inSpotLightMap = all( lessThan( abs( spotLightCoord * 2. - 1. ), vec3( 1.0 ) ) );
			spotColor = texture2D( spotLightMap[ SPOT_LIGHT_MAP_INDEX ], spotLightCoord.xy );
			directLight.color = inSpotLightMap ? directLight.color * spotColor.rgb : directLight.color;
		#endif
		#undef SPOT_LIGHT_MAP_INDEX
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		spotLightShadow = spotLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( spotShadowMap[ i ], spotLightShadow.shadowMapSize, spotLightShadow.shadowIntensity, spotLightShadow.shadowBias, spotLightShadow.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
	DirectionalLight directionalLight;
	#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) {
		directionalLight = directionalLights[ i ];
		getDirectionalLightInfo( directionalLight, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )
		directionalLightShadow = directionalLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )
	RectAreaLight rectAreaLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_RECT_AREA_LIGHTS; i ++ ) {
		rectAreaLight = rectAreaLights[ i ];
		RE_Direct_RectArea( rectAreaLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if defined( RE_IndirectDiffuse )
	vec3 iblIrradiance = vec3( 0.0 );
	vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );
	#if defined( USE_LIGHT_PROBES )
		irradiance += getLightProbeIrradiance( lightProbe, geometryNormal );
	#endif
	#if ( NUM_HEMI_LIGHTS > 0 )
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_HEMI_LIGHTS; i ++ ) {
			irradiance += getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal );
		}
		#pragma unroll_loop_end
	#endif
#endif
#if defined( RE_IndirectSpecular )
	vec3 radiance = vec3( 0.0 );
	vec3 clearcoatRadiance = vec3( 0.0 );
#endif`,pS=`#if defined( RE_IndirectDiffuse )
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;
		irradiance += lightMapIrradiance;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD ) && defined( ENVMAP_TYPE_CUBE_UV )
		iblIrradiance += getIBLIrradiance( geometryNormal );
	#endif
#endif
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
	#ifdef USE_ANISOTROPY
		radiance += getIBLAnisotropyRadiance( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy );
	#else
		radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );
	#endif
	#ifdef USE_CLEARCOAT
		clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );
	#endif
#endif`,mS=`#if defined( RE_IndirectDiffuse )
	RE_IndirectDiffuse( irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif
#if defined( RE_IndirectSpecular )
	RE_IndirectSpecular( radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif`,gS=`#if defined( USE_LOGDEPTHBUF )
	gl_FragDepth = vIsPerspective == 0.0 ? gl_FragCoord.z : log2( vFragDepth ) * logDepthBufFC * 0.5;
#endif`,xS=`#if defined( USE_LOGDEPTHBUF )
	uniform float logDepthBufFC;
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,vS=`#ifdef USE_LOGDEPTHBUF
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,_S=`#ifdef USE_LOGDEPTHBUF
	vFragDepth = 1.0 + gl_Position.w;
	vIsPerspective = float( isPerspectiveMatrix( projectionMatrix ) );
#endif`,yS=`#ifdef USE_MAP
	vec4 sampledDiffuseColor = texture2D( map, vMapUv );
	#ifdef DECODE_VIDEO_TEXTURE
		sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
	#endif
	diffuseColor *= sampledDiffuseColor;
#endif`,SS=`#ifdef USE_MAP
	uniform sampler2D map;
#endif`,MS=`#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
	#if defined( USE_POINTS_UV )
		vec2 uv = vUv;
	#else
		vec2 uv = ( uvTransform * vec3( gl_PointCoord.x, 1.0 - gl_PointCoord.y, 1 ) ).xy;
	#endif
#endif
#ifdef USE_MAP
	diffuseColor *= texture2D( map, uv );
#endif
#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, uv ).g;
#endif`,ES=`#if defined( USE_POINTS_UV )
	varying vec2 vUv;
#else
	#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
		uniform mat3 uvTransform;
	#endif
#endif
#ifdef USE_MAP
	uniform sampler2D map;
#endif
#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,wS=`float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
	vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv );
	metalnessFactor *= texelMetalness.b;
#endif`,bS=`#ifdef USE_METALNESSMAP
	uniform sampler2D metalnessMap;
#endif`,TS=`#ifdef USE_INSTANCING_MORPH
	float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	float morphTargetBaseInfluence = texelFetch( morphTexture, ivec2( 0, gl_InstanceID ), 0 ).r;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		morphTargetInfluences[i] =  texelFetch( morphTexture, ivec2( i + 1, gl_InstanceID ), 0 ).r;
	}
#endif`,AS=`#if defined( USE_MORPHCOLORS )
	vColor *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		#if defined( USE_COLOR_ALPHA )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ) * morphTargetInfluences[ i ];
		#elif defined( USE_COLOR )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ).rgb * morphTargetInfluences[ i ];
		#endif
	}
#endif`,CS=`#ifdef USE_MORPHNORMALS
	objectNormal *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) objectNormal += getMorph( gl_VertexID, i, 1 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,RS=`#ifdef USE_MORPHTARGETS
	#ifndef USE_INSTANCING_MORPH
		uniform float morphTargetBaseInfluence;
		uniform float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	#endif
	uniform sampler2DArray morphTargetsTexture;
	uniform ivec2 morphTargetsTextureSize;
	vec4 getMorph( const in int vertexIndex, const in int morphTargetIndex, const in int offset ) {
		int texelIndex = vertexIndex * MORPHTARGETS_TEXTURE_STRIDE + offset;
		int y = texelIndex / morphTargetsTextureSize.x;
		int x = texelIndex - y * morphTargetsTextureSize.x;
		ivec3 morphUV = ivec3( x, y, morphTargetIndex );
		return texelFetch( morphTargetsTexture, morphUV, 0 );
	}
#endif`,NS=`#ifdef USE_MORPHTARGETS
	transformed *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) transformed += getMorph( gl_VertexID, i, 0 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,PS=`float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef FLAT_SHADED
	vec3 fdx = dFdx( vViewPosition );
	vec3 fdy = dFdy( vViewPosition );
	vec3 normal = normalize( cross( fdx, fdy ) );
#else
	vec3 normal = normalize( vNormal );
	#ifdef DOUBLE_SIDED
		normal *= faceDirection;
	#endif
#endif
#if defined( USE_NORMALMAP_TANGENTSPACE ) || defined( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY )
	#ifdef USE_TANGENT
		mat3 tbn = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn = getTangentFrame( - vViewPosition, normal,
		#if defined( USE_NORMALMAP )
			vNormalMapUv
		#elif defined( USE_CLEARCOAT_NORMALMAP )
			vClearcoatNormalMapUv
		#else
			vUv
		#endif
		);
	#endif
	#if defined( DOUBLE_SIDED ) && ! defined( FLAT_SHADED )
		tbn[0] *= faceDirection;
		tbn[1] *= faceDirection;
	#endif
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	#ifdef USE_TANGENT
		mat3 tbn2 = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn2 = getTangentFrame( - vViewPosition, normal, vClearcoatNormalMapUv );
	#endif
	#if defined( DOUBLE_SIDED ) && ! defined( FLAT_SHADED )
		tbn2[0] *= faceDirection;
		tbn2[1] *= faceDirection;
	#endif
#endif
vec3 nonPerturbedNormal = normal;`,LS=`#ifdef USE_NORMALMAP_OBJECTSPACE
	normal = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#ifdef FLIP_SIDED
		normal = - normal;
	#endif
	#ifdef DOUBLE_SIDED
		normal = normal * faceDirection;
	#endif
	normal = normalize( normalMatrix * normal );
#elif defined( USE_NORMALMAP_TANGENTSPACE )
	vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	mapN.xy *= normalScale;
	normal = normalize( tbn * mapN );
#elif defined( USE_BUMPMAP )
	normal = perturbNormalArb( - vViewPosition, normal, dHdxy_fwd(), faceDirection );
#endif`,DS=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,IS=`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,US=`#ifndef FLAT_SHADED
	vNormal = normalize( transformedNormal );
	#ifdef USE_TANGENT
		vTangent = normalize( transformedTangent );
		vBitangent = normalize( cross( vNormal, vTangent ) * tangent.w );
	#endif
#endif`,OS=`#ifdef USE_NORMALMAP
	uniform sampler2D normalMap;
	uniform vec2 normalScale;
#endif
#ifdef USE_NORMALMAP_OBJECTSPACE
	uniform mat3 normalMatrix;
#endif
#if ! defined ( USE_TANGENT ) && ( defined ( USE_NORMALMAP_TANGENTSPACE ) || defined ( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY ) )
	mat3 getTangentFrame( vec3 eye_pos, vec3 surf_norm, vec2 uv ) {
		vec3 q0 = dFdx( eye_pos.xyz );
		vec3 q1 = dFdy( eye_pos.xyz );
		vec2 st0 = dFdx( uv.st );
		vec2 st1 = dFdy( uv.st );
		vec3 N = surf_norm;
		vec3 q1perp = cross( q1, N );
		vec3 q0perp = cross( N, q0 );
		vec3 T = q1perp * st0.x + q0perp * st1.x;
		vec3 B = q1perp * st0.y + q0perp * st1.y;
		float det = max( dot( T, T ), dot( B, B ) );
		float scale = ( det == 0.0 ) ? 0.0 : inversesqrt( det );
		return mat3( T * scale, B * scale, N );
	}
#endif`,kS=`#ifdef USE_CLEARCOAT
	vec3 clearcoatNormal = nonPerturbedNormal;
#endif`,FS=`#ifdef USE_CLEARCOAT_NORMALMAP
	vec3 clearcoatMapN = texture2D( clearcoatNormalMap, vClearcoatNormalMapUv ).xyz * 2.0 - 1.0;
	clearcoatMapN.xy *= clearcoatNormalScale;
	clearcoatNormal = normalize( tbn2 * clearcoatMapN );
#endif`,zS=`#ifdef USE_CLEARCOATMAP
	uniform sampler2D clearcoatMap;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform sampler2D clearcoatNormalMap;
	uniform vec2 clearcoatNormalScale;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform sampler2D clearcoatRoughnessMap;
#endif`,BS=`#ifdef USE_IRIDESCENCEMAP
	uniform sampler2D iridescenceMap;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform sampler2D iridescenceThicknessMap;
#endif`,HS=`#ifdef OPAQUE
diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
diffuseColor.a *= material.transmissionAlpha;
#endif
gl_FragColor = vec4( outgoingLight, diffuseColor.a );`,jS=`vec3 packNormalToRGB( const in vec3 normal ) {
	return normalize( normal ) * 0.5 + 0.5;
}
vec3 unpackRGBToNormal( const in vec3 rgb ) {
	return 2.0 * rgb.xyz - 1.0;
}
const float PackUpscale = 256. / 255.;const float UnpackDownscale = 255. / 256.;const float ShiftRight8 = 1. / 256.;
const float Inv255 = 1. / 255.;
const vec4 PackFactors = vec4( 1.0, 256.0, 256.0 * 256.0, 256.0 * 256.0 * 256.0 );
const vec2 UnpackFactors2 = vec2( UnpackDownscale, 1.0 / PackFactors.g );
const vec3 UnpackFactors3 = vec3( UnpackDownscale / PackFactors.rg, 1.0 / PackFactors.b );
const vec4 UnpackFactors4 = vec4( UnpackDownscale / PackFactors.rgb, 1.0 / PackFactors.a );
vec4 packDepthToRGBA( const in float v ) {
	if( v <= 0.0 )
		return vec4( 0., 0., 0., 0. );
	if( v >= 1.0 )
		return vec4( 1., 1., 1., 1. );
	float vuf;
	float af = modf( v * PackFactors.a, vuf );
	float bf = modf( vuf * ShiftRight8, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec4( vuf * Inv255, gf * PackUpscale, bf * PackUpscale, af );
}
vec3 packDepthToRGB( const in float v ) {
	if( v <= 0.0 )
		return vec3( 0., 0., 0. );
	if( v >= 1.0 )
		return vec3( 1., 1., 1. );
	float vuf;
	float bf = modf( v * PackFactors.b, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec3( vuf * Inv255, gf * PackUpscale, bf );
}
vec2 packDepthToRG( const in float v ) {
	if( v <= 0.0 )
		return vec2( 0., 0. );
	if( v >= 1.0 )
		return vec2( 1., 1. );
	float vuf;
	float gf = modf( v * 256., vuf );
	return vec2( vuf * Inv255, gf );
}
float unpackRGBAToDepth( const in vec4 v ) {
	return dot( v, UnpackFactors4 );
}
float unpackRGBToDepth( const in vec3 v ) {
	return dot( v, UnpackFactors3 );
}
float unpackRGToDepth( const in vec2 v ) {
	return v.r * UnpackFactors2.r + v.g * UnpackFactors2.g;
}
vec4 pack2HalfToRGBA( const in vec2 v ) {
	vec4 r = vec4( v.x, fract( v.x * 255.0 ), v.y, fract( v.y * 255.0 ) );
	return vec4( r.x - r.y / 255.0, r.y, r.z - r.w / 255.0, r.w );
}
vec2 unpackRGBATo2Half( const in vec4 v ) {
	return vec2( v.x + ( v.y / 255.0 ), v.z + ( v.w / 255.0 ) );
}
float viewZToOrthographicDepth( const in float viewZ, const in float near, const in float far ) {
	return ( viewZ + near ) / ( near - far );
}
float orthographicDepthToViewZ( const in float depth, const in float near, const in float far ) {
	return depth * ( near - far ) - near;
}
float viewZToPerspectiveDepth( const in float viewZ, const in float near, const in float far ) {
	return ( ( near + viewZ ) * far ) / ( ( far - near ) * viewZ );
}
float perspectiveDepthToViewZ( const in float depth, const in float near, const in float far ) {
	return ( near * far ) / ( ( far - near ) * depth - far );
}`,VS=`#ifdef PREMULTIPLIED_ALPHA
	gl_FragColor.rgb *= gl_FragColor.a;
#endif`,GS=`vec4 mvPosition = vec4( transformed, 1.0 );
#ifdef USE_BATCHING
	mvPosition = batchingMatrix * mvPosition;
#endif
#ifdef USE_INSTANCING
	mvPosition = instanceMatrix * mvPosition;
#endif
mvPosition = modelViewMatrix * mvPosition;
gl_Position = projectionMatrix * mvPosition;`,WS=`#ifdef DITHERING
	gl_FragColor.rgb = dithering( gl_FragColor.rgb );
#endif`,XS=`#ifdef DITHERING
	vec3 dithering( vec3 color ) {
		float grid_position = rand( gl_FragCoord.xy );
		vec3 dither_shift_RGB = vec3( 0.25 / 255.0, -0.25 / 255.0, 0.25 / 255.0 );
		dither_shift_RGB = mix( 2.0 * dither_shift_RGB, -2.0 * dither_shift_RGB, grid_position );
		return color + dither_shift_RGB;
	}
#endif`,YS=`float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
	vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
	roughnessFactor *= texelRoughness.g;
#endif`,$S=`#ifdef USE_ROUGHNESSMAP
	uniform sampler2D roughnessMap;
#endif`,qS=`#if NUM_SPOT_LIGHT_COORDS > 0
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#if NUM_SPOT_LIGHT_MAPS > 0
	uniform sampler2D spotLightMap[ NUM_SPOT_LIGHT_MAPS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform sampler2D directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		uniform sampler2D spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform sampler2D pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
	float texture2DCompare( sampler2D depths, vec2 uv, float compare ) {
		return step( compare, unpackRGBAToDepth( texture2D( depths, uv ) ) );
	}
	vec2 texture2DDistribution( sampler2D shadow, vec2 uv ) {
		return unpackRGBATo2Half( texture2D( shadow, uv ) );
	}
	float VSMShadow (sampler2D shadow, vec2 uv, float compare ){
		float occlusion = 1.0;
		vec2 distribution = texture2DDistribution( shadow, uv );
		float hard_shadow = step( compare , distribution.x );
		if (hard_shadow != 1.0 ) {
			float distance = compare - distribution.x ;
			float variance = max( 0.00000, distribution.y * distribution.y );
			float softness_probability = variance / (variance + distance * distance );			softness_probability = clamp( ( softness_probability - 0.3 ) / ( 0.95 - 0.3 ), 0.0, 1.0 );			occlusion = clamp( max( hard_shadow, softness_probability ), 0.0, 1.0 );
		}
		return occlusion;
	}
	float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
		float shadow = 1.0;
		shadowCoord.xyz /= shadowCoord.w;
		shadowCoord.z += shadowBias;
		bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
		bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
		if ( frustumTest ) {
		#if defined( SHADOWMAP_TYPE_PCF )
			vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
			float dx0 = - texelSize.x * shadowRadius;
			float dy0 = - texelSize.y * shadowRadius;
			float dx1 = + texelSize.x * shadowRadius;
			float dy1 = + texelSize.y * shadowRadius;
			float dx2 = dx0 / 2.0;
			float dy2 = dy0 / 2.0;
			float dx3 = dx1 / 2.0;
			float dy3 = dy1 / 2.0;
			shadow = (
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, dy0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, dy2 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy, shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx2, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx3, dy3 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx0, dy1 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( 0.0, dy1 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, shadowCoord.xy + vec2( dx1, dy1 ), shadowCoord.z )
			) * ( 1.0 / 17.0 );
		#elif defined( SHADOWMAP_TYPE_PCF_SOFT )
			vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
			float dx = texelSize.x;
			float dy = texelSize.y;
			vec2 uv = shadowCoord.xy;
			vec2 f = fract( uv * shadowMapSize + 0.5 );
			uv -= f * texelSize;
			shadow = (
				texture2DCompare( shadowMap, uv, shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + vec2( dx, 0.0 ), shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + vec2( 0.0, dy ), shadowCoord.z ) +
				texture2DCompare( shadowMap, uv + texelSize, shadowCoord.z ) +
				mix( texture2DCompare( shadowMap, uv + vec2( -dx, 0.0 ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, 0.0 ), shadowCoord.z ),
					 f.x ) +
				mix( texture2DCompare( shadowMap, uv + vec2( -dx, dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, dy ), shadowCoord.z ),
					 f.x ) +
				mix( texture2DCompare( shadowMap, uv + vec2( 0.0, -dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( 0.0, 2.0 * dy ), shadowCoord.z ),
					 f.y ) +
				mix( texture2DCompare( shadowMap, uv + vec2( dx, -dy ), shadowCoord.z ),
					 texture2DCompare( shadowMap, uv + vec2( dx, 2.0 * dy ), shadowCoord.z ),
					 f.y ) +
				mix( mix( texture2DCompare( shadowMap, uv + vec2( -dx, -dy ), shadowCoord.z ),
						  texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, -dy ), shadowCoord.z ),
						  f.x ),
					 mix( texture2DCompare( shadowMap, uv + vec2( -dx, 2.0 * dy ), shadowCoord.z ),
						  texture2DCompare( shadowMap, uv + vec2( 2.0 * dx, 2.0 * dy ), shadowCoord.z ),
						  f.x ),
					 f.y )
			) * ( 1.0 / 9.0 );
		#elif defined( SHADOWMAP_TYPE_VSM )
			shadow = VSMShadow( shadowMap, shadowCoord.xy, shadowCoord.z );
		#else
			shadow = texture2DCompare( shadowMap, shadowCoord.xy, shadowCoord.z );
		#endif
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
	vec2 cubeToUV( vec3 v, float texelSizeY ) {
		vec3 absV = abs( v );
		float scaleToCube = 1.0 / max( absV.x, max( absV.y, absV.z ) );
		absV *= scaleToCube;
		v *= scaleToCube * ( 1.0 - 2.0 * texelSizeY );
		vec2 planar = v.xy;
		float almostATexel = 1.5 * texelSizeY;
		float almostOne = 1.0 - almostATexel;
		if ( absV.z >= almostOne ) {
			if ( v.z > 0.0 )
				planar.x = 4.0 - v.x;
		} else if ( absV.x >= almostOne ) {
			float signX = sign( v.x );
			planar.x = v.z * signX + 2.0 * signX;
		} else if ( absV.y >= almostOne ) {
			float signY = sign( v.y );
			planar.x = v.x + 2.0 * signY + 2.0;
			planar.y = v.z * signY - 2.0;
		}
		return vec2( 0.125, 0.25 ) * planar + vec2( 0.375, 0.75 );
	}
	float getPointShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		float shadow = 1.0;
		vec3 lightToPosition = shadowCoord.xyz;
		
		float lightToPositionLength = length( lightToPosition );
		if ( lightToPositionLength - shadowCameraFar <= 0.0 && lightToPositionLength - shadowCameraNear >= 0.0 ) {
			float dp = ( lightToPositionLength - shadowCameraNear ) / ( shadowCameraFar - shadowCameraNear );			dp += shadowBias;
			vec3 bd3D = normalize( lightToPosition );
			vec2 texelSize = vec2( 1.0 ) / ( shadowMapSize * vec2( 4.0, 2.0 ) );
			#if defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_PCF_SOFT ) || defined( SHADOWMAP_TYPE_VSM )
				vec2 offset = vec2( - 1, 1 ) * shadowRadius * texelSize.y;
				shadow = (
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xyy, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yyy, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xyx, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yyx, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xxy, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yxy, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.xxx, texelSize.y ), dp ) +
					texture2DCompare( shadowMap, cubeToUV( bd3D + offset.yxx, texelSize.y ), dp )
				) * ( 1.0 / 9.0 );
			#else
				shadow = texture2DCompare( shadowMap, cubeToUV( bd3D, texelSize.y ), dp );
			#endif
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
#endif`,KS=`#if NUM_SPOT_LIGHT_COORDS > 0
	uniform mat4 spotLightMatrix[ NUM_SPOT_LIGHT_COORDS ];
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform mat4 pointShadowMatrix[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
#endif`,ZS=`#if ( defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 0 || NUM_POINT_LIGHT_SHADOWS > 0 ) ) || ( NUM_SPOT_LIGHT_COORDS > 0 )
	vec3 shadowWorldNormal = inverseTransformDirection( transformedNormal, viewMatrix );
	vec4 shadowWorldPosition;
#endif
#if defined( USE_SHADOWMAP )
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * directionalLightShadows[ i ].shadowNormalBias, 0 );
			vDirectionalShadowCoord[ i ] = directionalShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * pointLightShadows[ i ].shadowNormalBias, 0 );
			vPointShadowCoord[ i ] = pointShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
#endif
#if NUM_SPOT_LIGHT_COORDS > 0
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_COORDS; i ++ ) {
		shadowWorldPosition = worldPosition;
		#if ( defined( USE_SHADOWMAP ) && UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
			shadowWorldPosition.xyz += shadowWorldNormal * spotLightShadows[ i ].shadowNormalBias;
		#endif
		vSpotLightCoord[ i ] = spotLightMatrix[ i ] * shadowWorldPosition;
	}
	#pragma unroll_loop_end
#endif`,JS=`float getShadowMask() {
	float shadow = 1.0;
	#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
		directionalLight = directionalLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( directionalShadowMap[ i ], directionalLight.shadowMapSize, directionalLight.shadowIntensity, directionalLight.shadowBias, directionalLight.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_SHADOWS; i ++ ) {
		spotLight = spotLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( spotShadowMap[ i ], spotLight.shadowMapSize, spotLight.shadowIntensity, spotLight.shadowBias, spotLight.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
		pointLight = pointLightShadows[ i ];
		shadow *= receiveShadow ? getPointShadow( pointShadowMap[ i ], pointLight.shadowMapSize, pointLight.shadowIntensity, pointLight.shadowBias, pointLight.shadowRadius, vPointShadowCoord[ i ], pointLight.shadowCameraNear, pointLight.shadowCameraFar ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#endif
	return shadow;
}`,QS=`#ifdef USE_SKINNING
	mat4 boneMatX = getBoneMatrix( skinIndex.x );
	mat4 boneMatY = getBoneMatrix( skinIndex.y );
	mat4 boneMatZ = getBoneMatrix( skinIndex.z );
	mat4 boneMatW = getBoneMatrix( skinIndex.w );
#endif`,eM=`#ifdef USE_SKINNING
	uniform mat4 bindMatrix;
	uniform mat4 bindMatrixInverse;
	uniform highp sampler2D boneTexture;
	mat4 getBoneMatrix( const in float i ) {
		int size = textureSize( boneTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( boneTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( boneTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( boneTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( boneTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
#endif`,tM=`#ifdef USE_SKINNING
	vec4 skinVertex = bindMatrix * vec4( transformed, 1.0 );
	vec4 skinned = vec4( 0.0 );
	skinned += boneMatX * skinVertex * skinWeight.x;
	skinned += boneMatY * skinVertex * skinWeight.y;
	skinned += boneMatZ * skinVertex * skinWeight.z;
	skinned += boneMatW * skinVertex * skinWeight.w;
	transformed = ( bindMatrixInverse * skinned ).xyz;
#endif`,nM=`#ifdef USE_SKINNING
	mat4 skinMatrix = mat4( 0.0 );
	skinMatrix += skinWeight.x * boneMatX;
	skinMatrix += skinWeight.y * boneMatY;
	skinMatrix += skinWeight.z * boneMatZ;
	skinMatrix += skinWeight.w * boneMatW;
	skinMatrix = bindMatrixInverse * skinMatrix * bindMatrix;
	objectNormal = vec4( skinMatrix * vec4( objectNormal, 0.0 ) ).xyz;
	#ifdef USE_TANGENT
		objectTangent = vec4( skinMatrix * vec4( objectTangent, 0.0 ) ).xyz;
	#endif
#endif`,iM=`float specularStrength;
#ifdef USE_SPECULARMAP
	vec4 texelSpecular = texture2D( specularMap, vSpecularMapUv );
	specularStrength = texelSpecular.r;
#else
	specularStrength = 1.0;
#endif`,rM=`#ifdef USE_SPECULARMAP
	uniform sampler2D specularMap;
#endif`,sM=`#if defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif`,oM=`#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
uniform float toneMappingExposure;
vec3 LinearToneMapping( vec3 color ) {
	return saturate( toneMappingExposure * color );
}
vec3 ReinhardToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	return saturate( color / ( vec3( 1.0 ) + color ) );
}
vec3 CineonToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	color = max( vec3( 0.0 ), color - 0.004 );
	return pow( ( color * ( 6.2 * color + 0.5 ) ) / ( color * ( 6.2 * color + 1.7 ) + 0.06 ), vec3( 2.2 ) );
}
vec3 RRTAndODTFit( vec3 v ) {
	vec3 a = v * ( v + 0.0245786 ) - 0.000090537;
	vec3 b = v * ( 0.983729 * v + 0.4329510 ) + 0.238081;
	return a / b;
}
vec3 ACESFilmicToneMapping( vec3 color ) {
	const mat3 ACESInputMat = mat3(
		vec3( 0.59719, 0.07600, 0.02840 ),		vec3( 0.35458, 0.90834, 0.13383 ),
		vec3( 0.04823, 0.01566, 0.83777 )
	);
	const mat3 ACESOutputMat = mat3(
		vec3(  1.60475, -0.10208, -0.00327 ),		vec3( -0.53108,  1.10813, -0.07276 ),
		vec3( -0.07367, -0.00605,  1.07602 )
	);
	color *= toneMappingExposure / 0.6;
	color = ACESInputMat * color;
	color = RRTAndODTFit( color );
	color = ACESOutputMat * color;
	return saturate( color );
}
const mat3 LINEAR_REC2020_TO_LINEAR_SRGB = mat3(
	vec3( 1.6605, - 0.1246, - 0.0182 ),
	vec3( - 0.5876, 1.1329, - 0.1006 ),
	vec3( - 0.0728, - 0.0083, 1.1187 )
);
const mat3 LINEAR_SRGB_TO_LINEAR_REC2020 = mat3(
	vec3( 0.6274, 0.0691, 0.0164 ),
	vec3( 0.3293, 0.9195, 0.0880 ),
	vec3( 0.0433, 0.0113, 0.8956 )
);
vec3 agxDefaultContrastApprox( vec3 x ) {
	vec3 x2 = x * x;
	vec3 x4 = x2 * x2;
	return + 15.5 * x4 * x2
		- 40.14 * x4 * x
		+ 31.96 * x4
		- 6.868 * x2 * x
		+ 0.4298 * x2
		+ 0.1191 * x
		- 0.00232;
}
vec3 AgXToneMapping( vec3 color ) {
	const mat3 AgXInsetMatrix = mat3(
		vec3( 0.856627153315983, 0.137318972929847, 0.11189821299995 ),
		vec3( 0.0951212405381588, 0.761241990602591, 0.0767994186031903 ),
		vec3( 0.0482516061458583, 0.101439036467562, 0.811302368396859 )
	);
	const mat3 AgXOutsetMatrix = mat3(
		vec3( 1.1271005818144368, - 0.1413297634984383, - 0.14132976349843826 ),
		vec3( - 0.11060664309660323, 1.157823702216272, - 0.11060664309660294 ),
		vec3( - 0.016493938717834573, - 0.016493938717834257, 1.2519364065950405 )
	);
	const float AgxMinEv = - 12.47393;	const float AgxMaxEv = 4.026069;
	color *= toneMappingExposure;
	color = LINEAR_SRGB_TO_LINEAR_REC2020 * color;
	color = AgXInsetMatrix * color;
	color = max( color, 1e-10 );	color = log2( color );
	color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );
	color = clamp( color, 0.0, 1.0 );
	color = agxDefaultContrastApprox( color );
	color = AgXOutsetMatrix * color;
	color = pow( max( vec3( 0.0 ), color ), vec3( 2.2 ) );
	color = LINEAR_REC2020_TO_LINEAR_SRGB * color;
	color = clamp( color, 0.0, 1.0 );
	return color;
}
vec3 NeutralToneMapping( vec3 color ) {
	const float StartCompression = 0.8 - 0.04;
	const float Desaturation = 0.15;
	color *= toneMappingExposure;
	float x = min( color.r, min( color.g, color.b ) );
	float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
	color -= offset;
	float peak = max( color.r, max( color.g, color.b ) );
	if ( peak < StartCompression ) return color;
	float d = 1. - StartCompression;
	float newPeak = 1. - d * d / ( peak + d - StartCompression );
	color *= newPeak / peak;
	float g = 1. - 1. / ( Desaturation * ( peak - newPeak ) + 1. );
	return mix( color, vec3( newPeak ), g );
}
vec3 CustomToneMapping( vec3 color ) { return color; }`,aM=`#ifdef USE_TRANSMISSION
	material.transmission = transmission;
	material.transmissionAlpha = 1.0;
	material.thickness = thickness;
	material.attenuationDistance = attenuationDistance;
	material.attenuationColor = attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		material.transmission *= texture2D( transmissionMap, vTransmissionMapUv ).r;
	#endif
	#ifdef USE_THICKNESSMAP
		material.thickness *= texture2D( thicknessMap, vThicknessMapUv ).g;
	#endif
	vec3 pos = vWorldPosition;
	vec3 v = normalize( cameraPosition - pos );
	vec3 n = inverseTransformDirection( normal, viewMatrix );
	vec4 transmitted = getIBLVolumeRefraction(
		n, v, material.roughness, material.diffuseColor, material.specularColor, material.specularF90,
		pos, modelMatrix, viewMatrix, projectionMatrix, material.dispersion, material.ior, material.thickness,
		material.attenuationColor, material.attenuationDistance );
	material.transmissionAlpha = mix( material.transmissionAlpha, transmitted.a, material.transmission );
	totalDiffuse = mix( totalDiffuse, transmitted.rgb, material.transmission );
#endif`,lM=`#ifdef USE_TRANSMISSION
	uniform float transmission;
	uniform float thickness;
	uniform float attenuationDistance;
	uniform vec3 attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		uniform sampler2D transmissionMap;
	#endif
	#ifdef USE_THICKNESSMAP
		uniform sampler2D thicknessMap;
	#endif
	uniform vec2 transmissionSamplerSize;
	uniform sampler2D transmissionSamplerMap;
	uniform mat4 modelMatrix;
	uniform mat4 projectionMatrix;
	varying vec3 vWorldPosition;
	float w0( float a ) {
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - a + 3.0 ) - 3.0 ) + 1.0 );
	}
	float w1( float a ) {
		return ( 1.0 / 6.0 ) * ( a *  a * ( 3.0 * a - 6.0 ) + 4.0 );
	}
	float w2( float a ){
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - 3.0 * a + 3.0 ) + 3.0 ) + 1.0 );
	}
	float w3( float a ) {
		return ( 1.0 / 6.0 ) * ( a * a * a );
	}
	float g0( float a ) {
		return w0( a ) + w1( a );
	}
	float g1( float a ) {
		return w2( a ) + w3( a );
	}
	float h0( float a ) {
		return - 1.0 + w1( a ) / ( w0( a ) + w1( a ) );
	}
	float h1( float a ) {
		return 1.0 + w3( a ) / ( w2( a ) + w3( a ) );
	}
	vec4 bicubic( sampler2D tex, vec2 uv, vec4 texelSize, float lod ) {
		uv = uv * texelSize.zw + 0.5;
		vec2 iuv = floor( uv );
		vec2 fuv = fract( uv );
		float g0x = g0( fuv.x );
		float g1x = g1( fuv.x );
		float h0x = h0( fuv.x );
		float h1x = h1( fuv.x );
		float h0y = h0( fuv.y );
		float h1y = h1( fuv.y );
		vec2 p0 = ( vec2( iuv.x + h0x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p1 = ( vec2( iuv.x + h1x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p2 = ( vec2( iuv.x + h0x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		vec2 p3 = ( vec2( iuv.x + h1x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		return g0( fuv.y ) * ( g0x * textureLod( tex, p0, lod ) + g1x * textureLod( tex, p1, lod ) ) +
			g1( fuv.y ) * ( g0x * textureLod( tex, p2, lod ) + g1x * textureLod( tex, p3, lod ) );
	}
	vec4 textureBicubic( sampler2D sampler, vec2 uv, float lod ) {
		vec2 fLodSize = vec2( textureSize( sampler, int( lod ) ) );
		vec2 cLodSize = vec2( textureSize( sampler, int( lod + 1.0 ) ) );
		vec2 fLodSizeInv = 1.0 / fLodSize;
		vec2 cLodSizeInv = 1.0 / cLodSize;
		vec4 fSample = bicubic( sampler, uv, vec4( fLodSizeInv, fLodSize ), floor( lod ) );
		vec4 cSample = bicubic( sampler, uv, vec4( cLodSizeInv, cLodSize ), ceil( lod ) );
		return mix( fSample, cSample, fract( lod ) );
	}
	vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix ) {
		vec3 refractionVector = refract( - v, normalize( n ), 1.0 / ior );
		vec3 modelScale;
		modelScale.x = length( vec3( modelMatrix[ 0 ].xyz ) );
		modelScale.y = length( vec3( modelMatrix[ 1 ].xyz ) );
		modelScale.z = length( vec3( modelMatrix[ 2 ].xyz ) );
		return normalize( refractionVector ) * thickness * modelScale;
	}
	float applyIorToRoughness( const in float roughness, const in float ior ) {
		return roughness * clamp( ior * 2.0 - 2.0, 0.0, 1.0 );
	}
	vec4 getTransmissionSample( const in vec2 fragCoord, const in float roughness, const in float ior ) {
		float lod = log2( transmissionSamplerSize.x ) * applyIorToRoughness( roughness, ior );
		return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );
	}
	vec3 volumeAttenuation( const in float transmissionDistance, const in vec3 attenuationColor, const in float attenuationDistance ) {
		if ( isinf( attenuationDistance ) ) {
			return vec3( 1.0 );
		} else {
			vec3 attenuationCoefficient = -log( attenuationColor ) / attenuationDistance;
			vec3 transmittance = exp( - attenuationCoefficient * transmissionDistance );			return transmittance;
		}
	}
	vec4 getIBLVolumeRefraction( const in vec3 n, const in vec3 v, const in float roughness, const in vec3 diffuseColor,
		const in vec3 specularColor, const in float specularF90, const in vec3 position, const in mat4 modelMatrix,
		const in mat4 viewMatrix, const in mat4 projMatrix, const in float dispersion, const in float ior, const in float thickness,
		const in vec3 attenuationColor, const in float attenuationDistance ) {
		vec4 transmittedLight;
		vec3 transmittance;
		#ifdef USE_DISPERSION
			float halfSpread = ( ior - 1.0 ) * 0.025 * dispersion;
			vec3 iors = vec3( ior - halfSpread, ior, ior + halfSpread );
			for ( int i = 0; i < 3; i ++ ) {
				vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, iors[ i ], modelMatrix );
				vec3 refractedRayExit = position + transmissionRay;
		
				vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
				vec2 refractionCoords = ndcPos.xy / ndcPos.w;
				refractionCoords += 1.0;
				refractionCoords /= 2.0;
		
				vec4 transmissionSample = getTransmissionSample( refractionCoords, roughness, iors[ i ] );
				transmittedLight[ i ] = transmissionSample[ i ];
				transmittedLight.a += transmissionSample.a;
				transmittance[ i ] = diffuseColor[ i ] * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance )[ i ];
			}
			transmittedLight.a /= 3.0;
		
		#else
		
			vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, ior, modelMatrix );
			vec3 refractedRayExit = position + transmissionRay;
			vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
			vec2 refractionCoords = ndcPos.xy / ndcPos.w;
			refractionCoords += 1.0;
			refractionCoords /= 2.0;
			transmittedLight = getTransmissionSample( refractionCoords, roughness, ior );
			transmittance = diffuseColor * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance );
		
		#endif
		vec3 attenuatedColor = transmittance * transmittedLight.rgb;
		vec3 F = EnvironmentBRDF( n, v, specularColor, specularF90, roughness );
		float transmittanceFactor = ( transmittance.r + transmittance.g + transmittance.b ) / 3.0;
		return vec4( ( 1.0 - F ) * attenuatedColor, 1.0 - ( 1.0 - transmittedLight.a ) * transmittanceFactor );
	}
#endif`,cM=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_SPECULARMAP
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,uM=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	uniform mat3 mapTransform;
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	uniform mat3 alphaMapTransform;
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	uniform mat3 lightMapTransform;
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	uniform mat3 aoMapTransform;
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	uniform mat3 bumpMapTransform;
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	uniform mat3 normalMapTransform;
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_DISPLACEMENTMAP
	uniform mat3 displacementMapTransform;
	varying vec2 vDisplacementMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	uniform mat3 emissiveMapTransform;
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	uniform mat3 metalnessMapTransform;
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	uniform mat3 roughnessMapTransform;
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	uniform mat3 anisotropyMapTransform;
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	uniform mat3 clearcoatMapTransform;
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform mat3 clearcoatNormalMapTransform;
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform mat3 clearcoatRoughnessMapTransform;
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	uniform mat3 sheenColorMapTransform;
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	uniform mat3 sheenRoughnessMapTransform;
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	uniform mat3 iridescenceMapTransform;
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform mat3 iridescenceThicknessMapTransform;
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SPECULARMAP
	uniform mat3 specularMapTransform;
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	uniform mat3 specularColorMapTransform;
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	uniform mat3 specularIntensityMapTransform;
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,dM=`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	vUv = vec3( uv, 1 ).xy;
#endif
#ifdef USE_MAP
	vMapUv = ( mapTransform * vec3( MAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ALPHAMAP
	vAlphaMapUv = ( alphaMapTransform * vec3( ALPHAMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_LIGHTMAP
	vLightMapUv = ( lightMapTransform * vec3( LIGHTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_AOMAP
	vAoMapUv = ( aoMapTransform * vec3( AOMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_BUMPMAP
	vBumpMapUv = ( bumpMapTransform * vec3( BUMPMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_NORMALMAP
	vNormalMapUv = ( normalMapTransform * vec3( NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_DISPLACEMENTMAP
	vDisplacementMapUv = ( displacementMapTransform * vec3( DISPLACEMENTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_EMISSIVEMAP
	vEmissiveMapUv = ( emissiveMapTransform * vec3( EMISSIVEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_METALNESSMAP
	vMetalnessMapUv = ( metalnessMapTransform * vec3( METALNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ROUGHNESSMAP
	vRoughnessMapUv = ( roughnessMapTransform * vec3( ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ANISOTROPYMAP
	vAnisotropyMapUv = ( anisotropyMapTransform * vec3( ANISOTROPYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOATMAP
	vClearcoatMapUv = ( clearcoatMapTransform * vec3( CLEARCOATMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	vClearcoatNormalMapUv = ( clearcoatNormalMapTransform * vec3( CLEARCOAT_NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	vClearcoatRoughnessMapUv = ( clearcoatRoughnessMapTransform * vec3( CLEARCOAT_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCEMAP
	vIridescenceMapUv = ( iridescenceMapTransform * vec3( IRIDESCENCEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	vIridescenceThicknessMapUv = ( iridescenceThicknessMapTransform * vec3( IRIDESCENCE_THICKNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_COLORMAP
	vSheenColorMapUv = ( sheenColorMapTransform * vec3( SHEEN_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	vSheenRoughnessMapUv = ( sheenRoughnessMapTransform * vec3( SHEEN_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULARMAP
	vSpecularMapUv = ( specularMapTransform * vec3( SPECULARMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_COLORMAP
	vSpecularColorMapUv = ( specularColorMapTransform * vec3( SPECULAR_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	vSpecularIntensityMapUv = ( specularIntensityMapTransform * vec3( SPECULAR_INTENSITYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_TRANSMISSIONMAP
	vTransmissionMapUv = ( transmissionMapTransform * vec3( TRANSMISSIONMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_THICKNESSMAP
	vThicknessMapUv = ( thicknessMapTransform * vec3( THICKNESSMAP_UV, 1 ) ).xy;
#endif`,hM=`#if defined( USE_ENVMAP ) || defined( DISTANCE ) || defined ( USE_SHADOWMAP ) || defined ( USE_TRANSMISSION ) || NUM_SPOT_LIGHT_COORDS > 0
	vec4 worldPosition = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING
		worldPosition = batchingMatrix * worldPosition;
	#endif
	#ifdef USE_INSTANCING
		worldPosition = instanceMatrix * worldPosition;
	#endif
	worldPosition = modelMatrix * worldPosition;
#endif`;const fM=`varying vec2 vUv;
uniform mat3 uvTransform;
void main() {
	vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,pM=`uniform sampler2D t2D;
uniform float backgroundIntensity;
varying vec2 vUv;
void main() {
	vec4 texColor = texture2D( t2D, vUv );
	#ifdef DECODE_VIDEO_TEXTURE
		texColor = vec4( mix( pow( texColor.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), texColor.rgb * 0.0773993808, vec3( lessThanEqual( texColor.rgb, vec3( 0.04045 ) ) ) ), texColor.w );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,mM=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,gM=`#ifdef ENVMAP_TYPE_CUBE
	uniform samplerCube envMap;
#elif defined( ENVMAP_TYPE_CUBE_UV )
	uniform sampler2D envMap;
#endif
uniform float flipEnvMap;
uniform float backgroundBlurriness;
uniform float backgroundIntensity;
uniform mat3 backgroundRotation;
varying vec3 vWorldDirection;
#include <cube_uv_reflection_fragment>
void main() {
	#ifdef ENVMAP_TYPE_CUBE
		vec4 texColor = textureCube( envMap, backgroundRotation * vec3( flipEnvMap * vWorldDirection.x, vWorldDirection.yz ) );
	#elif defined( ENVMAP_TYPE_CUBE_UV )
		vec4 texColor = textureCubeUV( envMap, backgroundRotation * vWorldDirection, backgroundBlurriness );
	#else
		vec4 texColor = vec4( 0.0, 0.0, 0.0, 1.0 );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,xM=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,vM=`uniform samplerCube tCube;
uniform float tFlip;
uniform float opacity;
varying vec3 vWorldDirection;
void main() {
	vec4 texColor = textureCube( tCube, vec3( tFlip * vWorldDirection.x, vWorldDirection.yz ) );
	gl_FragColor = texColor;
	gl_FragColor.a *= opacity;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,_M=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
varying vec2 vHighPrecisionZW;
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vHighPrecisionZW = gl_Position.zw;
}`,yM=`#if DEPTH_PACKING == 3200
	uniform float opacity;
#endif
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
varying vec2 vHighPrecisionZW;
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#if DEPTH_PACKING == 3200
		diffuseColor.a = opacity;
	#endif
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <logdepthbuf_fragment>
	float fragCoordZ = 0.5 * vHighPrecisionZW[0] / vHighPrecisionZW[1] + 0.5;
	#if DEPTH_PACKING == 3200
		gl_FragColor = vec4( vec3( 1.0 - fragCoordZ ), opacity );
	#elif DEPTH_PACKING == 3201
		gl_FragColor = packDepthToRGBA( fragCoordZ );
	#elif DEPTH_PACKING == 3202
		gl_FragColor = vec4( packDepthToRGB( fragCoordZ ), 1.0 );
	#elif DEPTH_PACKING == 3203
		gl_FragColor = vec4( packDepthToRG( fragCoordZ ), 0.0, 1.0 );
	#endif
}`,SM=`#define DISTANCE
varying vec3 vWorldPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <worldpos_vertex>
	#include <clipping_planes_vertex>
	vWorldPosition = worldPosition.xyz;
}`,MM=`#define DISTANCE
uniform vec3 referencePosition;
uniform float nearDistance;
uniform float farDistance;
varying vec3 vWorldPosition;
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <clipping_planes_pars_fragment>
void main () {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	float dist = length( vWorldPosition - referencePosition );
	dist = ( dist - nearDistance ) / ( farDistance - nearDistance );
	dist = saturate( dist );
	gl_FragColor = packDepthToRGBA( dist );
}`,EM=`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
}`,wM=`uniform sampler2D tEquirect;
varying vec3 vWorldDirection;
#include <common>
void main() {
	vec3 direction = normalize( vWorldDirection );
	vec2 sampleUV = equirectUv( direction );
	gl_FragColor = texture2D( tEquirect, sampleUV );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,bM=`uniform float scale;
attribute float lineDistance;
varying float vLineDistance;
#include <common>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	vLineDistance = scale * lineDistance;
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,TM=`uniform vec3 diffuse;
uniform float opacity;
uniform float dashSize;
uniform float totalSize;
varying float vLineDistance;
#include <common>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	if ( mod( vLineDistance, totalSize ) > dashSize ) {
		discard;
	}
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,AM=`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#if defined ( USE_ENVMAP ) || defined ( USE_SKINNING )
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinbase_vertex>
		#include <skinnormal_vertex>
		#include <defaultnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <fog_vertex>
}`,CM=`uniform vec3 diffuse;
uniform float opacity;
#ifndef FLAT_SHADED
	varying vec3 vNormal;
#endif
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;
	#else
		reflectedLight.indirectDiffuse += vec3( 1.0 );
	#endif
	#include <aomap_fragment>
	reflectedLight.indirectDiffuse *= diffuseColor.rgb;
	vec3 outgoingLight = reflectedLight.indirectDiffuse;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,RM=`#define LAMBERT
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,NM=`#define LAMBERT
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_lambert_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_lambert_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,PM=`#define MATCAP
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <displacementmap_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
	vViewPosition = - mvPosition.xyz;
}`,LM=`#define MATCAP
uniform vec3 diffuse;
uniform float opacity;
uniform sampler2D matcap;
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	vec3 viewDir = normalize( vViewPosition );
	vec3 x = normalize( vec3( viewDir.z, 0.0, - viewDir.x ) );
	vec3 y = cross( viewDir, x );
	vec2 uv = vec2( dot( x, normal ), dot( y, normal ) ) * 0.495 + 0.5;
	#ifdef USE_MATCAP
		vec4 matcapColor = texture2D( matcap, uv );
	#else
		vec4 matcapColor = vec4( vec3( mix( 0.2, 0.8, uv.y ) ), 1.0 );
	#endif
	vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,DM=`#define NORMAL
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	vViewPosition = - mvPosition.xyz;
#endif
}`,IM=`#define NORMAL
uniform float opacity;
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <packing>
#include <uv_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 0.0, 0.0, 0.0, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	gl_FragColor = vec4( packNormalToRGB( normal ), diffuseColor.a );
	#ifdef OPAQUE
		gl_FragColor.a = 1.0;
	#endif
}`,UM=`#define PHONG
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,OM=`#define PHONG
uniform vec3 diffuse;
uniform vec3 emissive;
uniform vec3 specular;
uniform float shininess;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_phong_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_phong_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + reflectedLight.directSpecular + reflectedLight.indirectSpecular + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,kM=`#define STANDARD
varying vec3 vViewPosition;
#ifdef USE_TRANSMISSION
	varying vec3 vWorldPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
#ifdef USE_TRANSMISSION
	vWorldPosition = worldPosition.xyz;
#endif
}`,FM=`#define STANDARD
#ifdef PHYSICAL
	#define IOR
	#define USE_SPECULAR
#endif
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float roughness;
uniform float metalness;
uniform float opacity;
#ifdef IOR
	uniform float ior;
#endif
#ifdef USE_SPECULAR
	uniform float specularIntensity;
	uniform vec3 specularColor;
	#ifdef USE_SPECULAR_COLORMAP
		uniform sampler2D specularColorMap;
	#endif
	#ifdef USE_SPECULAR_INTENSITYMAP
		uniform sampler2D specularIntensityMap;
	#endif
#endif
#ifdef USE_CLEARCOAT
	uniform float clearcoat;
	uniform float clearcoatRoughness;
#endif
#ifdef USE_DISPERSION
	uniform float dispersion;
#endif
#ifdef USE_IRIDESCENCE
	uniform float iridescence;
	uniform float iridescenceIOR;
	uniform float iridescenceThicknessMinimum;
	uniform float iridescenceThicknessMaximum;
#endif
#ifdef USE_SHEEN
	uniform vec3 sheenColor;
	uniform float sheenRoughness;
	#ifdef USE_SHEEN_COLORMAP
		uniform sampler2D sheenColorMap;
	#endif
	#ifdef USE_SHEEN_ROUGHNESSMAP
		uniform sampler2D sheenRoughnessMap;
	#endif
#endif
#ifdef USE_ANISOTROPY
	uniform vec2 anisotropyVector;
	#ifdef USE_ANISOTROPYMAP
		uniform sampler2D anisotropyMap;
	#endif
#endif
varying vec3 vViewPosition;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <iridescence_fragment>
#include <cube_uv_reflection_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_physical_pars_fragment>
#include <transmission_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <clearcoat_pars_fragment>
#include <iridescence_pars_fragment>
#include <roughnessmap_pars_fragment>
#include <metalnessmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <roughnessmap_fragment>
	#include <metalnessmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <clearcoat_normal_fragment_begin>
	#include <clearcoat_normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_physical_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 totalDiffuse = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse;
	vec3 totalSpecular = reflectedLight.directSpecular + reflectedLight.indirectSpecular;
	#include <transmission_fragment>
	vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;
	#ifdef USE_SHEEN
		float sheenEnergyComp = 1.0 - 0.157 * max3( material.sheenColor );
		outgoingLight = outgoingLight * sheenEnergyComp + sheenSpecularDirect + sheenSpecularIndirect;
	#endif
	#ifdef USE_CLEARCOAT
		float dotNVcc = saturate( dot( geometryClearcoatNormal, geometryViewDir ) );
		vec3 Fcc = F_Schlick( material.clearcoatF0, material.clearcoatF90, dotNVcc );
		outgoingLight = outgoingLight * ( 1.0 - material.clearcoat * Fcc ) + ( clearcoatSpecularDirect + clearcoatSpecularIndirect ) * material.clearcoat;
	#endif
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,zM=`#define TOON
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,BM=`#define TOON
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <packing>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <gradientmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_toon_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_toon_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,HM=`uniform float size;
uniform float scale;
#include <common>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
#ifdef USE_POINTS_UV
	varying vec2 vUv;
	uniform mat3 uvTransform;
#endif
void main() {
	#ifdef USE_POINTS_UV
		vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	#endif
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	gl_PointSize = size;
	#ifdef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) gl_PointSize *= ( scale / - mvPosition.z );
	#endif
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <fog_vertex>
}`,jM=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <color_pars_fragment>
#include <map_particle_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_particle_fragment>
	#include <color_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,VM=`#include <common>
#include <batching_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <shadowmap_pars_vertex>
void main() {
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,GM=`uniform vec3 color;
uniform float opacity;
#include <common>
#include <packing>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <logdepthbuf_pars_fragment>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
void main() {
	#include <logdepthbuf_fragment>
	gl_FragColor = vec4( color, opacity * ( 1.0 - getShadowMask() ) );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`,WM=`uniform float rotation;
uniform vec2 center;
#include <common>
#include <uv_pars_vertex>
#include <fog_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	vec4 mvPosition = modelViewMatrix[ 3 ];
	vec2 scale = vec2( length( modelMatrix[ 0 ].xyz ), length( modelMatrix[ 1 ].xyz ) );
	#ifndef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) scale *= - mvPosition.z;
	#endif
	vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;
	vec2 rotatedPosition;
	rotatedPosition.x = cos( rotation ) * alignedPosition.x - sin( rotation ) * alignedPosition.y;
	rotatedPosition.y = sin( rotation ) * alignedPosition.x + cos( rotation ) * alignedPosition.y;
	mvPosition.xy += rotatedPosition;
	gl_Position = projectionMatrix * mvPosition;
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,XM=`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`,mt={alphahash_fragment:p1,alphahash_pars_fragment:m1,alphamap_fragment:g1,alphamap_pars_fragment:x1,alphatest_fragment:v1,alphatest_pars_fragment:_1,aomap_fragment:y1,aomap_pars_fragment:S1,batching_pars_vertex:M1,batching_vertex:E1,begin_vertex:w1,beginnormal_vertex:b1,bsdfs:T1,iridescence_fragment:A1,bumpmap_pars_fragment:C1,clipping_planes_fragment:R1,clipping_planes_pars_fragment:N1,clipping_planes_pars_vertex:P1,clipping_planes_vertex:L1,color_fragment:D1,color_pars_fragment:I1,color_pars_vertex:U1,color_vertex:O1,common:k1,cube_uv_reflection_fragment:F1,defaultnormal_vertex:z1,displacementmap_pars_vertex:B1,displacementmap_vertex:H1,emissivemap_fragment:j1,emissivemap_pars_fragment:V1,colorspace_fragment:G1,colorspace_pars_fragment:W1,envmap_fragment:X1,envmap_common_pars_fragment:Y1,envmap_pars_fragment:$1,envmap_pars_vertex:q1,envmap_physical_pars_fragment:oS,envmap_vertex:K1,fog_vertex:Z1,fog_pars_vertex:J1,fog_fragment:Q1,fog_pars_fragment:eS,gradientmap_pars_fragment:tS,lightmap_pars_fragment:nS,lights_lambert_fragment:iS,lights_lambert_pars_fragment:rS,lights_pars_begin:sS,lights_toon_fragment:aS,lights_toon_pars_fragment:lS,lights_phong_fragment:cS,lights_phong_pars_fragment:uS,lights_physical_fragment:dS,lights_physical_pars_fragment:hS,lights_fragment_begin:fS,lights_fragment_maps:pS,lights_fragment_end:mS,logdepthbuf_fragment:gS,logdepthbuf_pars_fragment:xS,logdepthbuf_pars_vertex:vS,logdepthbuf_vertex:_S,map_fragment:yS,map_pars_fragment:SS,map_particle_fragment:MS,map_particle_pars_fragment:ES,metalnessmap_fragment:wS,metalnessmap_pars_fragment:bS,morphinstance_vertex:TS,morphcolor_vertex:AS,morphnormal_vertex:CS,morphtarget_pars_vertex:RS,morphtarget_vertex:NS,normal_fragment_begin:PS,normal_fragment_maps:LS,normal_pars_fragment:DS,normal_pars_vertex:IS,normal_vertex:US,normalmap_pars_fragment:OS,clearcoat_normal_fragment_begin:kS,clearcoat_normal_fragment_maps:FS,clearcoat_pars_fragment:zS,iridescence_pars_fragment:BS,opaque_fragment:HS,packing:jS,premultiplied_alpha_fragment:VS,project_vertex:GS,dithering_fragment:WS,dithering_pars_fragment:XS,roughnessmap_fragment:YS,roughnessmap_pars_fragment:$S,shadowmap_pars_fragment:qS,shadowmap_pars_vertex:KS,shadowmap_vertex:ZS,shadowmask_pars_fragment:JS,skinbase_vertex:QS,skinning_pars_vertex:eM,skinning_vertex:tM,skinnormal_vertex:nM,specularmap_fragment:iM,specularmap_pars_fragment:rM,tonemapping_fragment:sM,tonemapping_pars_fragment:oM,transmission_fragment:aM,transmission_pars_fragment:lM,uv_pars_fragment:cM,uv_pars_vertex:uM,uv_vertex:dM,worldpos_vertex:hM,background_vert:fM,background_frag:pM,backgroundCube_vert:mM,backgroundCube_frag:gM,cube_vert:xM,cube_frag:vM,depth_vert:_M,depth_frag:yM,distanceRGBA_vert:SM,distanceRGBA_frag:MM,equirect_vert:EM,equirect_frag:wM,linedashed_vert:bM,linedashed_frag:TM,meshbasic_vert:AM,meshbasic_frag:CM,meshlambert_vert:RM,meshlambert_frag:NM,meshmatcap_vert:PM,meshmatcap_frag:LM,meshnormal_vert:DM,meshnormal_frag:IM,meshphong_vert:UM,meshphong_frag:OM,meshphysical_vert:kM,meshphysical_frag:FM,meshtoon_vert:zM,meshtoon_frag:BM,points_vert:HM,points_frag:jM,shadow_vert:VM,shadow_frag:GM,sprite_vert:WM,sprite_frag:XM},De={common:{diffuse:{value:new _t(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new ft},alphaMap:{value:null},alphaMapTransform:{value:new ft},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new ft}},envmap:{envMap:{value:null},envMapRotation:{value:new ft},flipEnvMap:{value:-1},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new ft}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new ft}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new ft},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new ft},normalScale:{value:new Ce(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new ft},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new ft}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new ft}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new ft}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new _t(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMap:{value:[]},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotShadowMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMap:{value:[]},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null}},points:{diffuse:{value:new _t(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new ft},alphaTest:{value:0},uvTransform:{value:new ft}},sprite:{diffuse:{value:new _t(16777215)},opacity:{value:1},center:{value:new Ce(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new ft},alphaMap:{value:null},alphaMapTransform:{value:new ft},alphaTest:{value:0}}},Pi={basic:{uniforms:Dn([De.common,De.specularmap,De.envmap,De.aomap,De.lightmap,De.fog]),vertexShader:mt.meshbasic_vert,fragmentShader:mt.meshbasic_frag},lambert:{uniforms:Dn([De.common,De.specularmap,De.envmap,De.aomap,De.lightmap,De.emissivemap,De.bumpmap,De.normalmap,De.displacementmap,De.fog,De.lights,{emissive:{value:new _t(0)}}]),vertexShader:mt.meshlambert_vert,fragmentShader:mt.meshlambert_frag},phong:{uniforms:Dn([De.common,De.specularmap,De.envmap,De.aomap,De.lightmap,De.emissivemap,De.bumpmap,De.normalmap,De.displacementmap,De.fog,De.lights,{emissive:{value:new _t(0)},specular:{value:new _t(1118481)},shininess:{value:30}}]),vertexShader:mt.meshphong_vert,fragmentShader:mt.meshphong_frag},standard:{uniforms:Dn([De.common,De.envmap,De.aomap,De.lightmap,De.emissivemap,De.bumpmap,De.normalmap,De.displacementmap,De.roughnessmap,De.metalnessmap,De.fog,De.lights,{emissive:{value:new _t(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:mt.meshphysical_vert,fragmentShader:mt.meshphysical_frag},toon:{uniforms:Dn([De.common,De.aomap,De.lightmap,De.emissivemap,De.bumpmap,De.normalmap,De.displacementmap,De.gradientmap,De.fog,De.lights,{emissive:{value:new _t(0)}}]),vertexShader:mt.meshtoon_vert,fragmentShader:mt.meshtoon_frag},matcap:{uniforms:Dn([De.common,De.bumpmap,De.normalmap,De.displacementmap,De.fog,{matcap:{value:null}}]),vertexShader:mt.meshmatcap_vert,fragmentShader:mt.meshmatcap_frag},points:{uniforms:Dn([De.points,De.fog]),vertexShader:mt.points_vert,fragmentShader:mt.points_frag},dashed:{uniforms:Dn([De.common,De.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:mt.linedashed_vert,fragmentShader:mt.linedashed_frag},depth:{uniforms:Dn([De.common,De.displacementmap]),vertexShader:mt.depth_vert,fragmentShader:mt.depth_frag},normal:{uniforms:Dn([De.common,De.bumpmap,De.normalmap,De.displacementmap,{opacity:{value:1}}]),vertexShader:mt.meshnormal_vert,fragmentShader:mt.meshnormal_frag},sprite:{uniforms:Dn([De.sprite,De.fog]),vertexShader:mt.sprite_vert,fragmentShader:mt.sprite_frag},background:{uniforms:{uvTransform:{value:new ft},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:mt.background_vert,fragmentShader:mt.background_frag},backgroundCube:{uniforms:{envMap:{value:null},flipEnvMap:{value:-1},backgroundBlurriness:{value:0},backgroundIntensity:{value:1},backgroundRotation:{value:new ft}},vertexShader:mt.backgroundCube_vert,fragmentShader:mt.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:mt.cube_vert,fragmentShader:mt.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:mt.equirect_vert,fragmentShader:mt.equirect_frag},distanceRGBA:{uniforms:Dn([De.common,De.displacementmap,{referencePosition:{value:new V},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:mt.distanceRGBA_vert,fragmentShader:mt.distanceRGBA_frag},shadow:{uniforms:Dn([De.lights,De.fog,{color:{value:new _t(0)},opacity:{value:1}}]),vertexShader:mt.shadow_vert,fragmentShader:mt.shadow_frag}};Pi.physical={uniforms:Dn([Pi.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new ft},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new ft},clearcoatNormalScale:{value:new Ce(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new ft},dispersion:{value:0},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new ft},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new ft},sheen:{value:0},sheenColor:{value:new _t(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new ft},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new ft},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new ft},transmissionSamplerSize:{value:new Ce},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new ft},attenuationDistance:{value:0},attenuationColor:{value:new _t(0)},specularColor:{value:new _t(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new ft},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new ft},anisotropyVector:{value:new Ce},anisotropyMap:{value:null},anisotropyMapTransform:{value:new ft}}]),vertexShader:mt.meshphysical_vert,fragmentShader:mt.meshphysical_frag};const ql={r:0,b:0,g:0},is=new Ii,YM=new Bt;function $M(s,e,t,r,o,l,d){const u=new _t(0);let h=l===!0?0:1,g,v,_=null,y=0,M=null;function E(N){let C=N.isScene===!0?N.background:null;return C&&C.isTexture&&(C=(N.backgroundBlurriness>0?t:e).get(C)),C}function w(N){let C=!1;const T=E(N);T===null?p(u,h):T&&T.isColor&&(p(T,1),C=!0);const B=s.xr.getEnvironmentBlendMode();B==="additive"?r.buffers.color.setClear(0,0,0,1,d):B==="alpha-blend"&&r.buffers.color.setClear(0,0,0,0,d),(s.autoClear||C)&&(r.buffers.depth.setTest(!0),r.buffers.depth.setMask(!0),r.buffers.color.setMask(!0),s.clear(s.autoClearColor,s.autoClearDepth,s.autoClearStencil))}function S(N,C){const T=E(C);T&&(T.isCubeTexture||T.mapping===wc)?(v===void 0&&(v=new vt(new Gt(1,1,1),new Fr({name:"BackgroundCubeMaterial",uniforms:vo(Pi.backgroundCube.uniforms),vertexShader:Pi.backgroundCube.vertexShader,fragmentShader:Pi.backgroundCube.fragmentShader,side:Gn,depthTest:!1,depthWrite:!1,fog:!1})),v.geometry.deleteAttribute("normal"),v.geometry.deleteAttribute("uv"),v.onBeforeRender=function(B,O,I){this.matrixWorld.copyPosition(I.matrixWorld)},Object.defineProperty(v.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),o.update(v)),is.copy(C.backgroundRotation),is.x*=-1,is.y*=-1,is.z*=-1,T.isCubeTexture&&T.isRenderTargetTexture===!1&&(is.y*=-1,is.z*=-1),v.material.uniforms.envMap.value=T,v.material.uniforms.flipEnvMap.value=T.isCubeTexture&&T.isRenderTargetTexture===!1?-1:1,v.material.uniforms.backgroundBlurriness.value=C.backgroundBlurriness,v.material.uniforms.backgroundIntensity.value=C.backgroundIntensity,v.material.uniforms.backgroundRotation.value.setFromMatrix4(YM.makeRotationFromEuler(is)),v.material.toneMapped=At.getTransfer(T.colorSpace)!==Ut,(_!==T||y!==T.version||M!==s.toneMapping)&&(v.material.needsUpdate=!0,_=T,y=T.version,M=s.toneMapping),v.layers.enableAll(),N.unshift(v,v.geometry,v.material,0,0,null)):T&&T.isTexture&&(g===void 0&&(g=new vt(new fs(2,2),new Fr({name:"BackgroundMaterial",uniforms:vo(Pi.background.uniforms),vertexShader:Pi.background.vertexShader,fragmentShader:Pi.background.fragmentShader,side:kr,depthTest:!1,depthWrite:!1,fog:!1})),g.geometry.deleteAttribute("normal"),Object.defineProperty(g.material,"map",{get:function(){return this.uniforms.t2D.value}}),o.update(g)),g.material.uniforms.t2D.value=T,g.material.uniforms.backgroundIntensity.value=C.backgroundIntensity,g.material.toneMapped=At.getTransfer(T.colorSpace)!==Ut,T.matrixAutoUpdate===!0&&T.updateMatrix(),g.material.uniforms.uvTransform.value.copy(T.matrix),(_!==T||y!==T.version||M!==s.toneMapping)&&(g.material.needsUpdate=!0,_=T,y=T.version,M=s.toneMapping),g.layers.enableAll(),N.unshift(g,g.geometry,g.material,0,0,null))}function p(N,C){N.getRGB(ql,Gg(s)),r.buffers.color.setClear(ql.r,ql.g,ql.b,C,d)}return{getClearColor:function(){return u},setClearColor:function(N,C=1){u.set(N),h=C,p(u,h)},getClearAlpha:function(){return h},setClearAlpha:function(N){h=N,p(u,h)},render:w,addToRenderList:S}}function qM(s,e){const t=s.getParameter(s.MAX_VERTEX_ATTRIBS),r={},o=y(null);let l=o,d=!1;function u(b,z,ee,q,le){let he=!1;const se=_(q,ee,z);l!==se&&(l=se,g(l.object)),he=M(b,q,ee,le),he&&E(b,q,ee,le),le!==null&&e.update(le,s.ELEMENT_ARRAY_BUFFER),(he||d)&&(d=!1,T(b,z,ee,q),le!==null&&s.bindBuffer(s.ELEMENT_ARRAY_BUFFER,e.get(le).buffer))}function h(){return s.createVertexArray()}function g(b){return s.bindVertexArray(b)}function v(b){return s.deleteVertexArray(b)}function _(b,z,ee){const q=ee.wireframe===!0;let le=r[b.id];le===void 0&&(le={},r[b.id]=le);let he=le[z.id];he===void 0&&(he={},le[z.id]=he);let se=he[q];return se===void 0&&(se=y(h()),he[q]=se),se}function y(b){const z=[],ee=[],q=[];for(let le=0;le<t;le++)z[le]=0,ee[le]=0,q[le]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:z,enabledAttributes:ee,attributeDivisors:q,object:b,attributes:{},index:null}}function M(b,z,ee,q){const le=l.attributes,he=z.attributes;let se=0;const ue=ee.getAttributes();for(const j in ue)if(ue[j].location>=0){const oe=le[j];let F=he[j];if(F===void 0&&(j==="instanceMatrix"&&b.instanceMatrix&&(F=b.instanceMatrix),j==="instanceColor"&&b.instanceColor&&(F=b.instanceColor)),oe===void 0||oe.attribute!==F||F&&oe.data!==F.data)return!0;se++}return l.attributesNum!==se||l.index!==q}function E(b,z,ee,q){const le={},he=z.attributes;let se=0;const ue=ee.getAttributes();for(const j in ue)if(ue[j].location>=0){let oe=he[j];oe===void 0&&(j==="instanceMatrix"&&b.instanceMatrix&&(oe=b.instanceMatrix),j==="instanceColor"&&b.instanceColor&&(oe=b.instanceColor));const F={};F.attribute=oe,oe&&oe.data&&(F.data=oe.data),le[j]=F,se++}l.attributes=le,l.attributesNum=se,l.index=q}function w(){const b=l.newAttributes;for(let z=0,ee=b.length;z<ee;z++)b[z]=0}function S(b){p(b,0)}function p(b,z){const ee=l.newAttributes,q=l.enabledAttributes,le=l.attributeDivisors;ee[b]=1,q[b]===0&&(s.enableVertexAttribArray(b),q[b]=1),le[b]!==z&&(s.vertexAttribDivisor(b,z),le[b]=z)}function N(){const b=l.newAttributes,z=l.enabledAttributes;for(let ee=0,q=z.length;ee<q;ee++)z[ee]!==b[ee]&&(s.disableVertexAttribArray(ee),z[ee]=0)}function C(b,z,ee,q,le,he,se){se===!0?s.vertexAttribIPointer(b,z,ee,le,he):s.vertexAttribPointer(b,z,ee,q,le,he)}function T(b,z,ee,q){w();const le=q.attributes,he=ee.getAttributes(),se=z.defaultAttributeValues;for(const ue in he){const j=he[ue];if(j.location>=0){let de=le[ue];if(de===void 0&&(ue==="instanceMatrix"&&b.instanceMatrix&&(de=b.instanceMatrix),ue==="instanceColor"&&b.instanceColor&&(de=b.instanceColor)),de!==void 0){const oe=de.normalized,F=de.itemSize,re=e.get(de);if(re===void 0)continue;const Re=re.buffer,Z=re.type,ce=re.bytesPerElement,ge=Z===s.INT||Z===s.UNSIGNED_INT||de.gpuType===$h;if(de.isInterleavedBufferAttribute){const fe=de.data,Ae=fe.stride,be=de.offset;if(fe.isInstancedInterleavedBuffer){for(let We=0;We<j.locationSize;We++)p(j.location+We,fe.meshPerAttribute);b.isInstancedMesh!==!0&&q._maxInstanceCount===void 0&&(q._maxInstanceCount=fe.meshPerAttribute*fe.count)}else for(let We=0;We<j.locationSize;We++)S(j.location+We);s.bindBuffer(s.ARRAY_BUFFER,Re);for(let We=0;We<j.locationSize;We++)C(j.location+We,F/j.locationSize,Z,oe,Ae*ce,(be+F/j.locationSize*We)*ce,ge)}else{if(de.isInstancedBufferAttribute){for(let fe=0;fe<j.locationSize;fe++)p(j.location+fe,de.meshPerAttribute);b.isInstancedMesh!==!0&&q._maxInstanceCount===void 0&&(q._maxInstanceCount=de.meshPerAttribute*de.count)}else for(let fe=0;fe<j.locationSize;fe++)S(j.location+fe);s.bindBuffer(s.ARRAY_BUFFER,Re);for(let fe=0;fe<j.locationSize;fe++)C(j.location+fe,F/j.locationSize,Z,oe,F*ce,F/j.locationSize*fe*ce,ge)}}else if(se!==void 0){const oe=se[ue];if(oe!==void 0)switch(oe.length){case 2:s.vertexAttrib2fv(j.location,oe);break;case 3:s.vertexAttrib3fv(j.location,oe);break;case 4:s.vertexAttrib4fv(j.location,oe);break;default:s.vertexAttrib1fv(j.location,oe)}}}}N()}function B(){U();for(const b in r){const z=r[b];for(const ee in z){const q=z[ee];for(const le in q)v(q[le].object),delete q[le];delete z[ee]}delete r[b]}}function O(b){if(r[b.id]===void 0)return;const z=r[b.id];for(const ee in z){const q=z[ee];for(const le in q)v(q[le].object),delete q[le];delete z[ee]}delete r[b.id]}function I(b){for(const z in r){const ee=r[z];if(ee[b.id]===void 0)continue;const q=ee[b.id];for(const le in q)v(q[le].object),delete q[le];delete ee[b.id]}}function U(){P(),d=!0,l!==o&&(l=o,g(l.object))}function P(){o.geometry=null,o.program=null,o.wireframe=!1}return{setup:u,reset:U,resetDefaultState:P,dispose:B,releaseStatesOfGeometry:O,releaseStatesOfProgram:I,initAttributes:w,enableAttribute:S,disableUnusedAttributes:N}}function KM(s,e,t){let r;function o(g){r=g}function l(g,v){s.drawArrays(r,g,v),t.update(v,r,1)}function d(g,v,_){_!==0&&(s.drawArraysInstanced(r,g,v,_),t.update(v,r,_))}function u(g,v,_){if(_===0)return;e.get("WEBGL_multi_draw").multiDrawArraysWEBGL(r,g,0,v,0,_);let M=0;for(let E=0;E<_;E++)M+=v[E];t.update(M,r,1)}function h(g,v,_,y){if(_===0)return;const M=e.get("WEBGL_multi_draw");if(M===null)for(let E=0;E<g.length;E++)d(g[E],v[E],y[E]);else{M.multiDrawArraysInstancedWEBGL(r,g,0,v,0,y,0,_);let E=0;for(let w=0;w<_;w++)E+=v[w]*y[w];t.update(E,r,1)}}this.setMode=o,this.render=l,this.renderInstances=d,this.renderMultiDraw=u,this.renderMultiDrawInstances=h}function ZM(s,e,t,r){let o;function l(){if(o!==void 0)return o;if(e.has("EXT_texture_filter_anisotropic")===!0){const I=e.get("EXT_texture_filter_anisotropic");o=s.getParameter(I.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else o=0;return o}function d(I){return!(I!==Mi&&r.convert(I)!==s.getParameter(s.IMPLEMENTATION_COLOR_READ_FORMAT))}function u(I){const U=I===Ea&&(e.has("EXT_color_buffer_half_float")||e.has("EXT_color_buffer_float"));return!(I!==rr&&r.convert(I)!==s.getParameter(s.IMPLEMENTATION_COLOR_READ_TYPE)&&I!==er&&!U)}function h(I){if(I==="highp"){if(s.getShaderPrecisionFormat(s.VERTEX_SHADER,s.HIGH_FLOAT).precision>0&&s.getShaderPrecisionFormat(s.FRAGMENT_SHADER,s.HIGH_FLOAT).precision>0)return"highp";I="mediump"}return I==="mediump"&&s.getShaderPrecisionFormat(s.VERTEX_SHADER,s.MEDIUM_FLOAT).precision>0&&s.getShaderPrecisionFormat(s.FRAGMENT_SHADER,s.MEDIUM_FLOAT).precision>0?"mediump":"lowp"}let g=t.precision!==void 0?t.precision:"highp";const v=h(g);v!==g&&(console.warn("THREE.WebGLRenderer:",g,"not supported, using",v,"instead."),g=v);const _=t.logarithmicDepthBuffer===!0,y=t.reverseDepthBuffer===!0&&e.has("EXT_clip_control"),M=s.getParameter(s.MAX_TEXTURE_IMAGE_UNITS),E=s.getParameter(s.MAX_VERTEX_TEXTURE_IMAGE_UNITS),w=s.getParameter(s.MAX_TEXTURE_SIZE),S=s.getParameter(s.MAX_CUBE_MAP_TEXTURE_SIZE),p=s.getParameter(s.MAX_VERTEX_ATTRIBS),N=s.getParameter(s.MAX_VERTEX_UNIFORM_VECTORS),C=s.getParameter(s.MAX_VARYING_VECTORS),T=s.getParameter(s.MAX_FRAGMENT_UNIFORM_VECTORS),B=E>0,O=s.getParameter(s.MAX_SAMPLES);return{isWebGL2:!0,getMaxAnisotropy:l,getMaxPrecision:h,textureFormatReadable:d,textureTypeReadable:u,precision:g,logarithmicDepthBuffer:_,reverseDepthBuffer:y,maxTextures:M,maxVertexTextures:E,maxTextureSize:w,maxCubemapSize:S,maxAttributes:p,maxVertexUniforms:N,maxVaryings:C,maxFragmentUniforms:T,vertexTextures:B,maxSamples:O}}function JM(s){const e=this;let t=null,r=0,o=!1,l=!1;const d=new Lr,u=new ft,h={value:null,needsUpdate:!1};this.uniform=h,this.numPlanes=0,this.numIntersection=0,this.init=function(_,y){const M=_.length!==0||y||r!==0||o;return o=y,r=_.length,M},this.beginShadows=function(){l=!0,v(null)},this.endShadows=function(){l=!1},this.setGlobalState=function(_,y){t=v(_,y,0)},this.setState=function(_,y,M){const E=_.clippingPlanes,w=_.clipIntersection,S=_.clipShadows,p=s.get(_);if(!o||E===null||E.length===0||l&&!S)l?v(null):g();else{const N=l?0:r,C=N*4;let T=p.clippingState||null;h.value=T,T=v(E,y,C,M);for(let B=0;B!==C;++B)T[B]=t[B];p.clippingState=T,this.numIntersection=w?this.numPlanes:0,this.numPlanes+=N}};function g(){h.value!==t&&(h.value=t,h.needsUpdate=r>0),e.numPlanes=r,e.numIntersection=0}function v(_,y,M,E){const w=_!==null?_.length:0;let S=null;if(w!==0){if(S=h.value,E!==!0||S===null){const p=M+w*4,N=y.matrixWorldInverse;u.getNormalMatrix(N),(S===null||S.length<p)&&(S=new Float32Array(p));for(let C=0,T=M;C!==w;++C,T+=4)d.copy(_[C]).applyMatrix4(N,u),d.normal.toArray(S,T),S[T+3]=d.constant}h.value=S,h.needsUpdate=!0}return e.numPlanes=w,e.numIntersection=0,S}}function QM(s){let e=new WeakMap;function t(d,u){return u===sh?d.mapping=po:u===oh&&(d.mapping=mo),d}function r(d){if(d&&d.isTexture){const u=d.mapping;if(u===sh||u===oh)if(e.has(d)){const h=e.get(d).texture;return t(h,d.mapping)}else{const h=d.image;if(h&&h.height>0){const g=new u1(h.height);return g.fromEquirectangularTexture(s,d),e.set(d,g),d.addEventListener("dispose",o),t(g.texture,d.mapping)}else return null}}return d}function o(d){const u=d.target;u.removeEventListener("dispose",o);const h=e.get(u);h!==void 0&&(e.delete(u),h.dispose())}function l(){e=new WeakMap}return{get:r,dispose:l}}class $g extends Wg{constructor(e=-1,t=1,r=1,o=-1,l=.1,d=2e3){super(),this.isOrthographicCamera=!0,this.type="OrthographicCamera",this.zoom=1,this.view=null,this.left=e,this.right=t,this.top=r,this.bottom=o,this.near=l,this.far=d,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.left=e.left,this.right=e.right,this.top=e.top,this.bottom=e.bottom,this.near=e.near,this.far=e.far,this.zoom=e.zoom,this.view=e.view===null?null:Object.assign({},e.view),this}setViewOffset(e,t,r,o,l,d){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=r,this.view.offsetY=o,this.view.width=l,this.view.height=d,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){const e=(this.right-this.left)/(2*this.zoom),t=(this.top-this.bottom)/(2*this.zoom),r=(this.right+this.left)/2,o=(this.top+this.bottom)/2;let l=r-e,d=r+e,u=o+t,h=o-t;if(this.view!==null&&this.view.enabled){const g=(this.right-this.left)/this.view.fullWidth/this.zoom,v=(this.top-this.bottom)/this.view.fullHeight/this.zoom;l+=g*this.view.offsetX,d=l+g*this.view.width,u-=v*this.view.offsetY,h=u-v*this.view.height}this.projectionMatrix.makeOrthographic(l,d,u,h,this.near,this.far,this.coordinateSystem),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){const t=super.toJSON(e);return t.object.zoom=this.zoom,t.object.left=this.left,t.object.right=this.right,t.object.top=this.top,t.object.bottom=this.bottom,t.object.near=this.near,t.object.far=this.far,this.view!==null&&(t.object.view=Object.assign({},this.view)),t}}const oo=4,g0=[.125,.215,.35,.446,.526,.582],as=20,Ud=new $g,x0=new _t;let Od=null,kd=0,Fd=0,zd=!1;const ss=(1+Math.sqrt(5))/2,eo=1/ss,v0=[new V(-ss,eo,0),new V(ss,eo,0),new V(-eo,0,ss),new V(eo,0,ss),new V(0,ss,-eo),new V(0,ss,eo),new V(-1,1,-1),new V(1,1,-1),new V(-1,1,1),new V(1,1,1)];class _0{constructor(e){this._renderer=e,this._pingPongRenderTarget=null,this._lodMax=0,this._cubeSize=0,this._lodPlanes=[],this._sizeLods=[],this._sigmas=[],this._blurMaterial=null,this._cubemapMaterial=null,this._equirectMaterial=null,this._compileMaterial(this._blurMaterial)}fromScene(e,t=0,r=.1,o=100){Od=this._renderer.getRenderTarget(),kd=this._renderer.getActiveCubeFace(),Fd=this._renderer.getActiveMipmapLevel(),zd=this._renderer.xr.enabled,this._renderer.xr.enabled=!1,this._setSize(256);const l=this._allocateTargets();return l.depthBuffer=!0,this._sceneToCubeUV(e,r,o,l),t>0&&this._blur(l,0,0,t),this._applyPMREM(l),this._cleanup(l),l}fromEquirectangular(e,t=null){return this._fromTexture(e,t)}fromCubemap(e,t=null){return this._fromTexture(e,t)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=M0(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=S0(),this._compileMaterial(this._equirectMaterial))}dispose(){this._dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose()}_setSize(e){this._lodMax=Math.floor(Math.log2(e)),this._cubeSize=Math.pow(2,this._lodMax)}_dispose(){this._blurMaterial!==null&&this._blurMaterial.dispose(),this._pingPongRenderTarget!==null&&this._pingPongRenderTarget.dispose();for(let e=0;e<this._lodPlanes.length;e++)this._lodPlanes[e].dispose()}_cleanup(e){this._renderer.setRenderTarget(Od,kd,Fd),this._renderer.xr.enabled=zd,e.scissorTest=!1,Kl(e,0,0,e.width,e.height)}_fromTexture(e,t){e.mapping===po||e.mapping===mo?this._setSize(e.image.length===0?16:e.image[0].width||e.image[0].image.width):this._setSize(e.image.width/4),Od=this._renderer.getRenderTarget(),kd=this._renderer.getActiveCubeFace(),Fd=this._renderer.getActiveMipmapLevel(),zd=this._renderer.xr.enabled,this._renderer.xr.enabled=!1;const r=t||this._allocateTargets();return this._textureToCubeUV(e,r),this._applyPMREM(r),this._cleanup(r),r}_allocateTargets(){const e=3*Math.max(this._cubeSize,112),t=4*this._cubeSize,r={magFilter:Di,minFilter:Di,generateMipmaps:!1,type:Ea,format:Mi,colorSpace:yo,depthBuffer:!1},o=y0(e,t,r);if(this._pingPongRenderTarget===null||this._pingPongRenderTarget.width!==e||this._pingPongRenderTarget.height!==t){this._pingPongRenderTarget!==null&&this._dispose(),this._pingPongRenderTarget=y0(e,t,r);const{_lodMax:l}=this;({sizeLods:this._sizeLods,lodPlanes:this._lodPlanes,sigmas:this._sigmas}=eE(l)),this._blurMaterial=tE(l,e,t)}return o}_compileMaterial(e){const t=new vt(this._lodPlanes[0],e);this._renderer.compile(t,Ud)}_sceneToCubeUV(e,t,r,o){const u=new li(90,1,t,r),h=[1,-1,1,1,1,1],g=[1,1,1,-1,-1,-1],v=this._renderer,_=v.autoClear,y=v.toneMapping;v.getClearColor(x0),v.toneMapping=Ur,v.autoClear=!1;const M=new Or({name:"PMREM.Background",side:Gn,depthWrite:!1,depthTest:!1}),E=new vt(new Gt,M);let w=!1;const S=e.background;S?S.isColor&&(M.color.copy(S),e.background=null,w=!0):(M.color.copy(x0),w=!0);for(let p=0;p<6;p++){const N=p%3;N===0?(u.up.set(0,h[p],0),u.lookAt(g[p],0,0)):N===1?(u.up.set(0,0,h[p]),u.lookAt(0,g[p],0)):(u.up.set(0,h[p],0),u.lookAt(0,0,g[p]));const C=this._cubeSize;Kl(o,N*C,p>2?C:0,C,C),v.setRenderTarget(o),w&&v.render(E,u),v.render(e,u)}E.geometry.dispose(),E.material.dispose(),v.toneMapping=y,v.autoClear=_,e.background=S}_textureToCubeUV(e,t){const r=this._renderer,o=e.mapping===po||e.mapping===mo;o?(this._cubemapMaterial===null&&(this._cubemapMaterial=M0()),this._cubemapMaterial.uniforms.flipEnvMap.value=e.isRenderTargetTexture===!1?-1:1):this._equirectMaterial===null&&(this._equirectMaterial=S0());const l=o?this._cubemapMaterial:this._equirectMaterial,d=new vt(this._lodPlanes[0],l),u=l.uniforms;u.envMap.value=e;const h=this._cubeSize;Kl(t,0,0,3*h,2*h),r.setRenderTarget(t),r.render(d,Ud)}_applyPMREM(e){const t=this._renderer,r=t.autoClear;t.autoClear=!1;const o=this._lodPlanes.length;for(let l=1;l<o;l++){const d=Math.sqrt(this._sigmas[l]*this._sigmas[l]-this._sigmas[l-1]*this._sigmas[l-1]),u=v0[(o-l-1)%v0.length];this._blur(e,l-1,l,d,u)}t.autoClear=r}_blur(e,t,r,o,l){const d=this._pingPongRenderTarget;this._halfBlur(e,d,t,r,o,"latitudinal",l),this._halfBlur(d,e,r,r,o,"longitudinal",l)}_halfBlur(e,t,r,o,l,d,u){const h=this._renderer,g=this._blurMaterial;d!=="latitudinal"&&d!=="longitudinal"&&console.error("blur direction must be either latitudinal or longitudinal!");const v=3,_=new vt(this._lodPlanes[o],g),y=g.uniforms,M=this._sizeLods[r]-1,E=isFinite(l)?Math.PI/(2*M):2*Math.PI/(2*as-1),w=l/E,S=isFinite(l)?1+Math.floor(v*w):as;S>as&&console.warn(`sigmaRadians, ${l}, is too large and will clip, as it requested ${S} samples when the maximum is set to ${as}`);const p=[];let N=0;for(let I=0;I<as;++I){const U=I/w,P=Math.exp(-U*U/2);p.push(P),I===0?N+=P:I<S&&(N+=2*P)}for(let I=0;I<p.length;I++)p[I]=p[I]/N;y.envMap.value=e.texture,y.samples.value=S,y.weights.value=p,y.latitudinal.value=d==="latitudinal",u&&(y.poleAxis.value=u);const{_lodMax:C}=this;y.dTheta.value=E,y.mipInt.value=C-r;const T=this._sizeLods[o],B=3*T*(o>C-oo?o-C+oo:0),O=4*(this._cubeSize-T);Kl(t,B,O,3*T,2*T),h.setRenderTarget(t),h.render(_,Ud)}}function eE(s){const e=[],t=[],r=[];let o=s;const l=s-oo+1+g0.length;for(let d=0;d<l;d++){const u=Math.pow(2,o);t.push(u);let h=1/u;d>s-oo?h=g0[d-s+oo-1]:d===0&&(h=0),r.push(h);const g=1/(u-2),v=-g,_=1+g,y=[v,v,_,v,_,_,v,v,_,_,v,_],M=6,E=6,w=3,S=2,p=1,N=new Float32Array(w*E*M),C=new Float32Array(S*E*M),T=new Float32Array(p*E*M);for(let O=0;O<M;O++){const I=O%3*2/3-1,U=O>2?0:-1,P=[I,U,0,I+2/3,U,0,I+2/3,U+1,0,I,U,0,I+2/3,U+1,0,I,U+1,0];N.set(P,w*E*O),C.set(y,S*E*O);const b=[O,O,O,O,O,O];T.set(b,p*E*O)}const B=new An;B.setAttribute("position",new wi(N,w)),B.setAttribute("uv",new wi(C,S)),B.setAttribute("faceIndex",new wi(T,p)),e.push(B),o>oo&&o--}return{lodPlanes:e,sizeLods:t,sigmas:r}}function y0(s,e,t){const r=new ds(s,e,t);return r.texture.mapping=wc,r.texture.name="PMREM.cubeUv",r.scissorTest=!0,r}function Kl(s,e,t,r,o){s.viewport.set(e,t,r,o),s.scissor.set(e,t,r,o)}function tE(s,e,t){const r=new Float32Array(as),o=new V(0,1,0);return new Fr({name:"SphericalGaussianBlur",defines:{n:as,CUBEUV_TEXEL_WIDTH:1/e,CUBEUV_TEXEL_HEIGHT:1/t,CUBEUV_MAX_MIP:`${s}.0`},uniforms:{envMap:{value:null},samples:{value:1},weights:{value:r},latitudinal:{value:!1},dTheta:{value:0},mipInt:{value:0},poleAxis:{value:o}},vertexShader:nf(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;
			uniform int samples;
			uniform float weights[ n ];
			uniform bool latitudinal;
			uniform float dTheta;
			uniform float mipInt;
			uniform vec3 poleAxis;

			#define ENVMAP_TYPE_CUBE_UV
			#include <cube_uv_reflection_fragment>

			vec3 getSample( float theta, vec3 axis ) {

				float cosTheta = cos( theta );
				// Rodrigues' axis-angle rotation
				vec3 sampleDirection = vOutputDirection * cosTheta
					+ cross( axis, vOutputDirection ) * sin( theta )
					+ axis * dot( axis, vOutputDirection ) * ( 1.0 - cosTheta );

				return bilinearCubeUV( envMap, sampleDirection, mipInt );

			}

			void main() {

				vec3 axis = latitudinal ? poleAxis : cross( poleAxis, vOutputDirection );

				if ( all( equal( axis, vec3( 0.0 ) ) ) ) {

					axis = vec3( vOutputDirection.z, 0.0, - vOutputDirection.x );

				}

				axis = normalize( axis );

				gl_FragColor = vec4( 0.0, 0.0, 0.0, 1.0 );
				gl_FragColor.rgb += weights[ 0 ] * getSample( 0.0, axis );

				for ( int i = 1; i < n; i++ ) {

					if ( i >= samples ) {

						break;

					}

					float theta = dTheta * float( i );
					gl_FragColor.rgb += weights[ i ] * getSample( -1.0 * theta, axis );
					gl_FragColor.rgb += weights[ i ] * getSample( theta, axis );

				}

			}
		`,blending:Ir,depthTest:!1,depthWrite:!1})}function S0(){return new Fr({name:"EquirectangularToCubeUV",uniforms:{envMap:{value:null}},vertexShader:nf(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;

			#include <common>

			void main() {

				vec3 outputDirection = normalize( vOutputDirection );
				vec2 uv = equirectUv( outputDirection );

				gl_FragColor = vec4( texture2D ( envMap, uv ).rgb, 1.0 );

			}
		`,blending:Ir,depthTest:!1,depthWrite:!1})}function M0(){return new Fr({name:"CubemapToCubeUV",uniforms:{envMap:{value:null},flipEnvMap:{value:-1}},vertexShader:nf(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			uniform float flipEnvMap;

			varying vec3 vOutputDirection;

			uniform samplerCube envMap;

			void main() {

				gl_FragColor = textureCube( envMap, vec3( flipEnvMap * vOutputDirection.x, vOutputDirection.yz ) );

			}
		`,blending:Ir,depthTest:!1,depthWrite:!1})}function nf(){return`

		precision mediump float;
		precision mediump int;

		attribute float faceIndex;

		varying vec3 vOutputDirection;

		// RH coordinate system; PMREM face-indexing convention
		vec3 getDirection( vec2 uv, float face ) {

			uv = 2.0 * uv - 1.0;

			vec3 direction = vec3( uv, 1.0 );

			if ( face == 0.0 ) {

				direction = direction.zyx; // ( 1, v, u ) pos x

			} else if ( face == 1.0 ) {

				direction = direction.xzy;
				direction.xz *= -1.0; // ( -u, 1, -v ) pos y

			} else if ( face == 2.0 ) {

				direction.x *= -1.0; // ( -u, v, 1 ) pos z

			} else if ( face == 3.0 ) {

				direction = direction.zyx;
				direction.xz *= -1.0; // ( -1, v, -u ) neg x

			} else if ( face == 4.0 ) {

				direction = direction.xzy;
				direction.xy *= -1.0; // ( -u, -1, v ) neg y

			} else if ( face == 5.0 ) {

				direction.z *= -1.0; // ( u, v, -1 ) neg z

			}

			return direction;

		}

		void main() {

			vOutputDirection = getDirection( uv, faceIndex );
			gl_Position = vec4( position, 1.0 );

		}
	`}function nE(s){let e=new WeakMap,t=null;function r(u){if(u&&u.isTexture){const h=u.mapping,g=h===sh||h===oh,v=h===po||h===mo;if(g||v){let _=e.get(u);const y=_!==void 0?_.texture.pmremVersion:0;if(u.isRenderTargetTexture&&u.pmremVersion!==y)return t===null&&(t=new _0(s)),_=g?t.fromEquirectangular(u,_):t.fromCubemap(u,_),_.texture.pmremVersion=u.pmremVersion,e.set(u,_),_.texture;if(_!==void 0)return _.texture;{const M=u.image;return g&&M&&M.height>0||v&&M&&o(M)?(t===null&&(t=new _0(s)),_=g?t.fromEquirectangular(u):t.fromCubemap(u),_.texture.pmremVersion=u.pmremVersion,e.set(u,_),u.addEventListener("dispose",l),_.texture):null}}}return u}function o(u){let h=0;const g=6;for(let v=0;v<g;v++)u[v]!==void 0&&h++;return h===g}function l(u){const h=u.target;h.removeEventListener("dispose",l);const g=e.get(h);g!==void 0&&(e.delete(h),g.dispose())}function d(){e=new WeakMap,t!==null&&(t.dispose(),t=null)}return{get:r,dispose:d}}function iE(s){const e={};function t(r){if(e[r]!==void 0)return e[r];let o;switch(r){case"WEBGL_depth_texture":o=s.getExtension("WEBGL_depth_texture")||s.getExtension("MOZ_WEBGL_depth_texture")||s.getExtension("WEBKIT_WEBGL_depth_texture");break;case"EXT_texture_filter_anisotropic":o=s.getExtension("EXT_texture_filter_anisotropic")||s.getExtension("MOZ_EXT_texture_filter_anisotropic")||s.getExtension("WEBKIT_EXT_texture_filter_anisotropic");break;case"WEBGL_compressed_texture_s3tc":o=s.getExtension("WEBGL_compressed_texture_s3tc")||s.getExtension("MOZ_WEBGL_compressed_texture_s3tc")||s.getExtension("WEBKIT_WEBGL_compressed_texture_s3tc");break;case"WEBGL_compressed_texture_pvrtc":o=s.getExtension("WEBGL_compressed_texture_pvrtc")||s.getExtension("WEBKIT_WEBGL_compressed_texture_pvrtc");break;default:o=s.getExtension(r)}return e[r]=o,o}return{has:function(r){return t(r)!==null},init:function(){t("EXT_color_buffer_float"),t("WEBGL_clip_cull_distance"),t("OES_texture_float_linear"),t("EXT_color_buffer_half_float"),t("WEBGL_multisampled_render_to_texture"),t("WEBGL_render_shared_exponent")},get:function(r){const o=t(r);return o===null&&la("THREE.WebGLRenderer: "+r+" extension not supported."),o}}}function rE(s,e,t,r){const o={},l=new WeakMap;function d(_){const y=_.target;y.index!==null&&e.remove(y.index);for(const E in y.attributes)e.remove(y.attributes[E]);for(const E in y.morphAttributes){const w=y.morphAttributes[E];for(let S=0,p=w.length;S<p;S++)e.remove(w[S])}y.removeEventListener("dispose",d),delete o[y.id];const M=l.get(y);M&&(e.remove(M),l.delete(y)),r.releaseStatesOfGeometry(y),y.isInstancedBufferGeometry===!0&&delete y._maxInstanceCount,t.memory.geometries--}function u(_,y){return o[y.id]===!0||(y.addEventListener("dispose",d),o[y.id]=!0,t.memory.geometries++),y}function h(_){const y=_.attributes;for(const E in y)e.update(y[E],s.ARRAY_BUFFER);const M=_.morphAttributes;for(const E in M){const w=M[E];for(let S=0,p=w.length;S<p;S++)e.update(w[S],s.ARRAY_BUFFER)}}function g(_){const y=[],M=_.index,E=_.attributes.position;let w=0;if(M!==null){const N=M.array;w=M.version;for(let C=0,T=N.length;C<T;C+=3){const B=N[C+0],O=N[C+1],I=N[C+2];y.push(B,O,O,I,I,B)}}else if(E!==void 0){const N=E.array;w=E.version;for(let C=0,T=N.length/3-1;C<T;C+=3){const B=C+0,O=C+1,I=C+2;y.push(B,O,O,I,I,B)}}else return;const S=new(Fg(y)?Vg:jg)(y,1);S.version=w;const p=l.get(_);p&&e.remove(p),l.set(_,S)}function v(_){const y=l.get(_);if(y){const M=_.index;M!==null&&y.version<M.version&&g(_)}else g(_);return l.get(_)}return{get:u,update:h,getWireframeAttribute:v}}function sE(s,e,t){let r;function o(y){r=y}let l,d;function u(y){l=y.type,d=y.bytesPerElement}function h(y,M){s.drawElements(r,M,l,y*d),t.update(M,r,1)}function g(y,M,E){E!==0&&(s.drawElementsInstanced(r,M,l,y*d,E),t.update(M,r,E))}function v(y,M,E){if(E===0)return;e.get("WEBGL_multi_draw").multiDrawElementsWEBGL(r,M,0,l,y,0,E);let S=0;for(let p=0;p<E;p++)S+=M[p];t.update(S,r,1)}function _(y,M,E,w){if(E===0)return;const S=e.get("WEBGL_multi_draw");if(S===null)for(let p=0;p<y.length;p++)g(y[p]/d,M[p],w[p]);else{S.multiDrawElementsInstancedWEBGL(r,M,0,l,y,0,w,0,E);let p=0;for(let N=0;N<E;N++)p+=M[N]*w[N];t.update(p,r,1)}}this.setMode=o,this.setIndex=u,this.render=h,this.renderInstances=g,this.renderMultiDraw=v,this.renderMultiDrawInstances=_}function oE(s){const e={geometries:0,textures:0},t={frame:0,calls:0,triangles:0,points:0,lines:0};function r(l,d,u){switch(t.calls++,d){case s.TRIANGLES:t.triangles+=u*(l/3);break;case s.LINES:t.lines+=u*(l/2);break;case s.LINE_STRIP:t.lines+=u*(l-1);break;case s.LINE_LOOP:t.lines+=u*l;break;case s.POINTS:t.points+=u*l;break;default:console.error("THREE.WebGLInfo: Unknown draw mode:",d);break}}function o(){t.calls=0,t.triangles=0,t.points=0,t.lines=0}return{memory:e,render:t,programs:null,autoReset:!0,reset:o,update:r}}function aE(s,e,t){const r=new WeakMap,o=new Jt;function l(d,u,h){const g=d.morphTargetInfluences,v=u.morphAttributes.position||u.morphAttributes.normal||u.morphAttributes.color,_=v!==void 0?v.length:0;let y=r.get(u);if(y===void 0||y.count!==_){let b=function(){U.dispose(),r.delete(u),u.removeEventListener("dispose",b)};var M=b;y!==void 0&&y.texture.dispose();const E=u.morphAttributes.position!==void 0,w=u.morphAttributes.normal!==void 0,S=u.morphAttributes.color!==void 0,p=u.morphAttributes.position||[],N=u.morphAttributes.normal||[],C=u.morphAttributes.color||[];let T=0;E===!0&&(T=1),w===!0&&(T=2),S===!0&&(T=3);let B=u.attributes.position.count*T,O=1;B>e.maxTextureSize&&(O=Math.ceil(B/e.maxTextureSize),B=e.maxTextureSize);const I=new Float32Array(B*O*4*_),U=new Bg(I,B,O,_);U.type=er,U.needsUpdate=!0;const P=T*4;for(let z=0;z<_;z++){const ee=p[z],q=N[z],le=C[z],he=B*O*4*z;for(let se=0;se<ee.count;se++){const ue=se*P;E===!0&&(o.fromBufferAttribute(ee,se),I[he+ue+0]=o.x,I[he+ue+1]=o.y,I[he+ue+2]=o.z,I[he+ue+3]=0),w===!0&&(o.fromBufferAttribute(q,se),I[he+ue+4]=o.x,I[he+ue+5]=o.y,I[he+ue+6]=o.z,I[he+ue+7]=0),S===!0&&(o.fromBufferAttribute(le,se),I[he+ue+8]=o.x,I[he+ue+9]=o.y,I[he+ue+10]=o.z,I[he+ue+11]=le.itemSize===4?o.w:1)}}y={count:_,texture:U,size:new Ce(B,O)},r.set(u,y),u.addEventListener("dispose",b)}if(d.isInstancedMesh===!0&&d.morphTexture!==null)h.getUniforms().setValue(s,"morphTexture",d.morphTexture,t);else{let E=0;for(let S=0;S<g.length;S++)E+=g[S];const w=u.morphTargetsRelative?1:1-E;h.getUniforms().setValue(s,"morphTargetBaseInfluence",w),h.getUniforms().setValue(s,"morphTargetInfluences",g)}h.getUniforms().setValue(s,"morphTargetsTexture",y.texture,t),h.getUniforms().setValue(s,"morphTargetsTextureSize",y.size)}return{update:l}}function lE(s,e,t,r){let o=new WeakMap;function l(h){const g=r.render.frame,v=h.geometry,_=e.get(h,v);if(o.get(_)!==g&&(e.update(_),o.set(_,g)),h.isInstancedMesh&&(h.hasEventListener("dispose",u)===!1&&h.addEventListener("dispose",u),o.get(h)!==g&&(t.update(h.instanceMatrix,s.ARRAY_BUFFER),h.instanceColor!==null&&t.update(h.instanceColor,s.ARRAY_BUFFER),o.set(h,g))),h.isSkinnedMesh){const y=h.skeleton;o.get(y)!==g&&(y.update(),o.set(y,g))}return _}function d(){o=new WeakMap}function u(h){const g=h.target;g.removeEventListener("dispose",u),t.remove(g.instanceMatrix),g.instanceColor!==null&&t.remove(g.instanceColor)}return{update:l,dispose:d}}class qg extends In{constructor(e,t,r,o,l,d,u,h,g,v=uo){if(v!==uo&&v!==xo)throw new Error("DepthTexture format must be either THREE.DepthFormat or THREE.DepthStencilFormat");r===void 0&&v===uo&&(r=us),r===void 0&&v===xo&&(r=go),super(null,o,l,d,u,h,v,r,g),this.isDepthTexture=!0,this.image={width:e,height:t},this.magFilter=u!==void 0?u:Ei,this.minFilter=h!==void 0?h:Ei,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(e){return super.copy(e),this.compareFunction=e.compareFunction,this}toJSON(e){const t=super.toJSON(e);return this.compareFunction!==null&&(t.compareFunction=this.compareFunction),t}}const Kg=new In,E0=new qg(1,1),Zg=new Bg,Jg=new $y,Qg=new Xg,w0=[],b0=[],T0=new Float32Array(16),A0=new Float32Array(9),C0=new Float32Array(4);function So(s,e,t){const r=s[0];if(r<=0||r>0)return s;const o=e*t;let l=w0[o];if(l===void 0&&(l=new Float32Array(o),w0[o]=l),e!==0){r.toArray(l,0);for(let d=1,u=0;d!==e;++d)u+=t,s[d].toArray(l,u)}return l}function un(s,e){if(s.length!==e.length)return!1;for(let t=0,r=s.length;t<r;t++)if(s[t]!==e[t])return!1;return!0}function dn(s,e){for(let t=0,r=e.length;t<r;t++)s[t]=e[t]}function Cc(s,e){let t=b0[e];t===void 0&&(t=new Int32Array(e),b0[e]=t);for(let r=0;r!==e;++r)t[r]=s.allocateTextureUnit();return t}function cE(s,e){const t=this.cache;t[0]!==e&&(s.uniform1f(this.addr,e),t[0]=e)}function uE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y)&&(s.uniform2f(this.addr,e.x,e.y),t[0]=e.x,t[1]=e.y);else{if(un(t,e))return;s.uniform2fv(this.addr,e),dn(t,e)}}function dE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z)&&(s.uniform3f(this.addr,e.x,e.y,e.z),t[0]=e.x,t[1]=e.y,t[2]=e.z);else if(e.r!==void 0)(t[0]!==e.r||t[1]!==e.g||t[2]!==e.b)&&(s.uniform3f(this.addr,e.r,e.g,e.b),t[0]=e.r,t[1]=e.g,t[2]=e.b);else{if(un(t,e))return;s.uniform3fv(this.addr,e),dn(t,e)}}function hE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z||t[3]!==e.w)&&(s.uniform4f(this.addr,e.x,e.y,e.z,e.w),t[0]=e.x,t[1]=e.y,t[2]=e.z,t[3]=e.w);else{if(un(t,e))return;s.uniform4fv(this.addr,e),dn(t,e)}}function fE(s,e){const t=this.cache,r=e.elements;if(r===void 0){if(un(t,e))return;s.uniformMatrix2fv(this.addr,!1,e),dn(t,e)}else{if(un(t,r))return;C0.set(r),s.uniformMatrix2fv(this.addr,!1,C0),dn(t,r)}}function pE(s,e){const t=this.cache,r=e.elements;if(r===void 0){if(un(t,e))return;s.uniformMatrix3fv(this.addr,!1,e),dn(t,e)}else{if(un(t,r))return;A0.set(r),s.uniformMatrix3fv(this.addr,!1,A0),dn(t,r)}}function mE(s,e){const t=this.cache,r=e.elements;if(r===void 0){if(un(t,e))return;s.uniformMatrix4fv(this.addr,!1,e),dn(t,e)}else{if(un(t,r))return;T0.set(r),s.uniformMatrix4fv(this.addr,!1,T0),dn(t,r)}}function gE(s,e){const t=this.cache;t[0]!==e&&(s.uniform1i(this.addr,e),t[0]=e)}function xE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y)&&(s.uniform2i(this.addr,e.x,e.y),t[0]=e.x,t[1]=e.y);else{if(un(t,e))return;s.uniform2iv(this.addr,e),dn(t,e)}}function vE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z)&&(s.uniform3i(this.addr,e.x,e.y,e.z),t[0]=e.x,t[1]=e.y,t[2]=e.z);else{if(un(t,e))return;s.uniform3iv(this.addr,e),dn(t,e)}}function _E(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z||t[3]!==e.w)&&(s.uniform4i(this.addr,e.x,e.y,e.z,e.w),t[0]=e.x,t[1]=e.y,t[2]=e.z,t[3]=e.w);else{if(un(t,e))return;s.uniform4iv(this.addr,e),dn(t,e)}}function yE(s,e){const t=this.cache;t[0]!==e&&(s.uniform1ui(this.addr,e),t[0]=e)}function SE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y)&&(s.uniform2ui(this.addr,e.x,e.y),t[0]=e.x,t[1]=e.y);else{if(un(t,e))return;s.uniform2uiv(this.addr,e),dn(t,e)}}function ME(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z)&&(s.uniform3ui(this.addr,e.x,e.y,e.z),t[0]=e.x,t[1]=e.y,t[2]=e.z);else{if(un(t,e))return;s.uniform3uiv(this.addr,e),dn(t,e)}}function EE(s,e){const t=this.cache;if(e.x!==void 0)(t[0]!==e.x||t[1]!==e.y||t[2]!==e.z||t[3]!==e.w)&&(s.uniform4ui(this.addr,e.x,e.y,e.z,e.w),t[0]=e.x,t[1]=e.y,t[2]=e.z,t[3]=e.w);else{if(un(t,e))return;s.uniform4uiv(this.addr,e),dn(t,e)}}function wE(s,e,t){const r=this.cache,o=t.allocateTextureUnit();r[0]!==o&&(s.uniform1i(this.addr,o),r[0]=o);let l;this.type===s.SAMPLER_2D_SHADOW?(E0.compareFunction=kg,l=E0):l=Kg,t.setTexture2D(e||l,o)}function bE(s,e,t){const r=this.cache,o=t.allocateTextureUnit();r[0]!==o&&(s.uniform1i(this.addr,o),r[0]=o),t.setTexture3D(e||Jg,o)}function TE(s,e,t){const r=this.cache,o=t.allocateTextureUnit();r[0]!==o&&(s.uniform1i(this.addr,o),r[0]=o),t.setTextureCube(e||Qg,o)}function AE(s,e,t){const r=this.cache,o=t.allocateTextureUnit();r[0]!==o&&(s.uniform1i(this.addr,o),r[0]=o),t.setTexture2DArray(e||Zg,o)}function CE(s){switch(s){case 5126:return cE;case 35664:return uE;case 35665:return dE;case 35666:return hE;case 35674:return fE;case 35675:return pE;case 35676:return mE;case 5124:case 35670:return gE;case 35667:case 35671:return xE;case 35668:case 35672:return vE;case 35669:case 35673:return _E;case 5125:return yE;case 36294:return SE;case 36295:return ME;case 36296:return EE;case 35678:case 36198:case 36298:case 36306:case 35682:return wE;case 35679:case 36299:case 36307:return bE;case 35680:case 36300:case 36308:case 36293:return TE;case 36289:case 36303:case 36311:case 36292:return AE}}function RE(s,e){s.uniform1fv(this.addr,e)}function NE(s,e){const t=So(e,this.size,2);s.uniform2fv(this.addr,t)}function PE(s,e){const t=So(e,this.size,3);s.uniform3fv(this.addr,t)}function LE(s,e){const t=So(e,this.size,4);s.uniform4fv(this.addr,t)}function DE(s,e){const t=So(e,this.size,4);s.uniformMatrix2fv(this.addr,!1,t)}function IE(s,e){const t=So(e,this.size,9);s.uniformMatrix3fv(this.addr,!1,t)}function UE(s,e){const t=So(e,this.size,16);s.uniformMatrix4fv(this.addr,!1,t)}function OE(s,e){s.uniform1iv(this.addr,e)}function kE(s,e){s.uniform2iv(this.addr,e)}function FE(s,e){s.uniform3iv(this.addr,e)}function zE(s,e){s.uniform4iv(this.addr,e)}function BE(s,e){s.uniform1uiv(this.addr,e)}function HE(s,e){s.uniform2uiv(this.addr,e)}function jE(s,e){s.uniform3uiv(this.addr,e)}function VE(s,e){s.uniform4uiv(this.addr,e)}function GE(s,e,t){const r=this.cache,o=e.length,l=Cc(t,o);un(r,l)||(s.uniform1iv(this.addr,l),dn(r,l));for(let d=0;d!==o;++d)t.setTexture2D(e[d]||Kg,l[d])}function WE(s,e,t){const r=this.cache,o=e.length,l=Cc(t,o);un(r,l)||(s.uniform1iv(this.addr,l),dn(r,l));for(let d=0;d!==o;++d)t.setTexture3D(e[d]||Jg,l[d])}function XE(s,e,t){const r=this.cache,o=e.length,l=Cc(t,o);un(r,l)||(s.uniform1iv(this.addr,l),dn(r,l));for(let d=0;d!==o;++d)t.setTextureCube(e[d]||Qg,l[d])}function YE(s,e,t){const r=this.cache,o=e.length,l=Cc(t,o);un(r,l)||(s.uniform1iv(this.addr,l),dn(r,l));for(let d=0;d!==o;++d)t.setTexture2DArray(e[d]||Zg,l[d])}function $E(s){switch(s){case 5126:return RE;case 35664:return NE;case 35665:return PE;case 35666:return LE;case 35674:return DE;case 35675:return IE;case 35676:return UE;case 5124:case 35670:return OE;case 35667:case 35671:return kE;case 35668:case 35672:return FE;case 35669:case 35673:return zE;case 5125:return BE;case 36294:return HE;case 36295:return jE;case 36296:return VE;case 35678:case 36198:case 36298:case 36306:case 35682:return GE;case 35679:case 36299:case 36307:return WE;case 35680:case 36300:case 36308:case 36293:return XE;case 36289:case 36303:case 36311:case 36292:return YE}}class qE{constructor(e,t,r){this.id=e,this.addr=r,this.cache=[],this.type=t.type,this.setValue=CE(t.type)}}class KE{constructor(e,t,r){this.id=e,this.addr=r,this.cache=[],this.type=t.type,this.size=t.size,this.setValue=$E(t.type)}}class ZE{constructor(e){this.id=e,this.seq=[],this.map={}}setValue(e,t,r){const o=this.seq;for(let l=0,d=o.length;l!==d;++l){const u=o[l];u.setValue(e,t[u.id],r)}}}const Bd=/(\w+)(\])?(\[|\.)?/g;function R0(s,e){s.seq.push(e),s.map[e.id]=e}function JE(s,e,t){const r=s.name,o=r.length;for(Bd.lastIndex=0;;){const l=Bd.exec(r),d=Bd.lastIndex;let u=l[1];const h=l[2]==="]",g=l[3];if(h&&(u=u|0),g===void 0||g==="["&&d+2===o){R0(t,g===void 0?new qE(u,s,e):new KE(u,s,e));break}else{let _=t.map[u];_===void 0&&(_=new ZE(u),R0(t,_)),t=_}}}class fc{constructor(e,t){this.seq=[],this.map={};const r=e.getProgramParameter(t,e.ACTIVE_UNIFORMS);for(let o=0;o<r;++o){const l=e.getActiveUniform(t,o),d=e.getUniformLocation(t,l.name);JE(l,d,this)}}setValue(e,t,r,o){const l=this.map[t];l!==void 0&&l.setValue(e,r,o)}setOptional(e,t,r){const o=t[r];o!==void 0&&this.setValue(e,r,o)}static upload(e,t,r,o){for(let l=0,d=t.length;l!==d;++l){const u=t[l],h=r[u.id];h.needsUpdate!==!1&&u.setValue(e,h.value,o)}}static seqWithValue(e,t){const r=[];for(let o=0,l=e.length;o!==l;++o){const d=e[o];d.id in t&&r.push(d)}return r}}function N0(s,e,t){const r=s.createShader(e);return s.shaderSource(r,t),s.compileShader(r),r}const QE=37297;let ew=0;function tw(s,e){const t=s.split(`
`),r=[],o=Math.max(e-6,0),l=Math.min(e+6,t.length);for(let d=o;d<l;d++){const u=d+1;r.push(`${u===e?">":" "} ${u}: ${t[d]}`)}return r.join(`
`)}const P0=new ft;function nw(s){At._getMatrix(P0,At.workingColorSpace,s);const e=`mat3( ${P0.elements.map(t=>t.toFixed(4))} )`;switch(At.getTransfer(s)){case bc:return[e,"LinearTransferOETF"];case Ut:return[e,"sRGBTransferOETF"];default:return console.warn("THREE.WebGLProgram: Unsupported color space: ",s),[e,"LinearTransferOETF"]}}function L0(s,e,t){const r=s.getShaderParameter(e,s.COMPILE_STATUS),o=s.getShaderInfoLog(e).trim();if(r&&o==="")return"";const l=/ERROR: 0:(\d+)/.exec(o);if(l){const d=parseInt(l[1]);return t.toUpperCase()+`

`+o+`

`+tw(s.getShaderSource(e),d)}else return o}function iw(s,e){const t=nw(e);return[`vec4 ${s}( vec4 value ) {`,`	return ${t[1]}( vec4( value.rgb * ${t[0]}, value.a ) );`,"}"].join(`
`)}function rw(s,e){let t;switch(e){case Sy:t="Linear";break;case My:t="Reinhard";break;case Ey:t="Cineon";break;case wg:t="ACESFilmic";break;case by:t="AgX";break;case Ty:t="Neutral";break;case wy:t="Custom";break;default:console.warn("THREE.WebGLProgram: Unsupported toneMapping:",e),t="Linear"}return"vec3 "+s+"( vec3 color ) { return "+t+"ToneMapping( color ); }"}const Zl=new V;function sw(){At.getLuminanceCoefficients(Zl);const s=Zl.x.toFixed(4),e=Zl.y.toFixed(4),t=Zl.z.toFixed(4);return["float luminance( const in vec3 rgb ) {",`	const vec3 weights = vec3( ${s}, ${e}, ${t} );`,"	return dot( weights, rgb );","}"].join(`
`)}function ow(s){return[s.extensionClipCullDistance?"#extension GL_ANGLE_clip_cull_distance : require":"",s.extensionMultiDraw?"#extension GL_ANGLE_multi_draw : require":""].filter(ca).join(`
`)}function aw(s){const e=[];for(const t in s){const r=s[t];r!==!1&&e.push("#define "+t+" "+r)}return e.join(`
`)}function lw(s,e){const t={},r=s.getProgramParameter(e,s.ACTIVE_ATTRIBUTES);for(let o=0;o<r;o++){const l=s.getActiveAttrib(e,o),d=l.name;let u=1;l.type===s.FLOAT_MAT2&&(u=2),l.type===s.FLOAT_MAT3&&(u=3),l.type===s.FLOAT_MAT4&&(u=4),t[d]={type:l.type,location:s.getAttribLocation(e,d),locationSize:u}}return t}function ca(s){return s!==""}function D0(s,e){const t=e.numSpotLightShadows+e.numSpotLightMaps-e.numSpotLightShadowsWithMaps;return s.replace(/NUM_DIR_LIGHTS/g,e.numDirLights).replace(/NUM_SPOT_LIGHTS/g,e.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,e.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,t).replace(/NUM_RECT_AREA_LIGHTS/g,e.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,e.numPointLights).replace(/NUM_HEMI_LIGHTS/g,e.numHemiLights).replace(/NUM_DIR_LIGHT_SHADOWS/g,e.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,e.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,e.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,e.numPointLightShadows)}function I0(s,e){return s.replace(/NUM_CLIPPING_PLANES/g,e.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,e.numClippingPlanes-e.numClipIntersection)}const cw=/^[ \t]*#include +<([\w\d./]+)>/gm;function kh(s){return s.replace(cw,dw)}const uw=new Map;function dw(s,e){let t=mt[e];if(t===void 0){const r=uw.get(e);if(r!==void 0)t=mt[r],console.warn('THREE.WebGLRenderer: Shader chunk "%s" has been deprecated. Use "%s" instead.',e,r);else throw new Error("Can not resolve #include <"+e+">")}return kh(t)}const hw=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function U0(s){return s.replace(hw,fw)}function fw(s,e,t,r){let o="";for(let l=parseInt(e);l<parseInt(t);l++)o+=r.replace(/\[\s*i\s*\]/g,"[ "+l+" ]").replace(/UNROLLED_LOOP_INDEX/g,l);return o}function O0(s){let e=`precision ${s.precision} float;
	precision ${s.precision} int;
	precision ${s.precision} sampler2D;
	precision ${s.precision} samplerCube;
	precision ${s.precision} sampler3D;
	precision ${s.precision} sampler2DArray;
	precision ${s.precision} sampler2DShadow;
	precision ${s.precision} samplerCubeShadow;
	precision ${s.precision} sampler2DArrayShadow;
	precision ${s.precision} isampler2D;
	precision ${s.precision} isampler3D;
	precision ${s.precision} isamplerCube;
	precision ${s.precision} isampler2DArray;
	precision ${s.precision} usampler2D;
	precision ${s.precision} usampler3D;
	precision ${s.precision} usamplerCube;
	precision ${s.precision} usampler2DArray;
	`;return s.precision==="highp"?e+=`
#define HIGH_PRECISION`:s.precision==="mediump"?e+=`
#define MEDIUM_PRECISION`:s.precision==="lowp"&&(e+=`
#define LOW_PRECISION`),e}function pw(s){let e="SHADOWMAP_TYPE_BASIC";return s.shadowMapType===Sg?e="SHADOWMAP_TYPE_PCF":s.shadowMapType===Mg?e="SHADOWMAP_TYPE_PCF_SOFT":s.shadowMapType===Ji&&(e="SHADOWMAP_TYPE_VSM"),e}function mw(s){let e="ENVMAP_TYPE_CUBE";if(s.envMap)switch(s.envMapMode){case po:case mo:e="ENVMAP_TYPE_CUBE";break;case wc:e="ENVMAP_TYPE_CUBE_UV";break}return e}function gw(s){let e="ENVMAP_MODE_REFLECTION";if(s.envMap)switch(s.envMapMode){case mo:e="ENVMAP_MODE_REFRACTION";break}return e}function xw(s){let e="ENVMAP_BLENDING_NONE";if(s.envMap)switch(s.combine){case Eg:e="ENVMAP_BLENDING_MULTIPLY";break;case _y:e="ENVMAP_BLENDING_MIX";break;case yy:e="ENVMAP_BLENDING_ADD";break}return e}function vw(s){const e=s.envMapCubeUVHeight;if(e===null)return null;const t=Math.log2(e)-2,r=1/e;return{texelWidth:1/(3*Math.max(Math.pow(2,t),112)),texelHeight:r,maxMip:t}}function _w(s,e,t,r){const o=s.getContext(),l=t.defines;let d=t.vertexShader,u=t.fragmentShader;const h=pw(t),g=mw(t),v=gw(t),_=xw(t),y=vw(t),M=ow(t),E=aw(l),w=o.createProgram();let S,p,N=t.glslVersion?"#version "+t.glslVersion+`
`:"";t.isRawShaderMaterial?(S=["#define SHADER_TYPE "+t.shaderType,"#define SHADER_NAME "+t.shaderName,E].filter(ca).join(`
`),S.length>0&&(S+=`
`),p=["#define SHADER_TYPE "+t.shaderType,"#define SHADER_NAME "+t.shaderName,E].filter(ca).join(`
`),p.length>0&&(p+=`
`)):(S=[O0(t),"#define SHADER_TYPE "+t.shaderType,"#define SHADER_NAME "+t.shaderName,E,t.extensionClipCullDistance?"#define USE_CLIP_DISTANCE":"",t.batching?"#define USE_BATCHING":"",t.batchingColor?"#define USE_BATCHING_COLOR":"",t.instancing?"#define USE_INSTANCING":"",t.instancingColor?"#define USE_INSTANCING_COLOR":"",t.instancingMorph?"#define USE_INSTANCING_MORPH":"",t.useFog&&t.fog?"#define USE_FOG":"",t.useFog&&t.fogExp2?"#define FOG_EXP2":"",t.map?"#define USE_MAP":"",t.envMap?"#define USE_ENVMAP":"",t.envMap?"#define "+v:"",t.lightMap?"#define USE_LIGHTMAP":"",t.aoMap?"#define USE_AOMAP":"",t.bumpMap?"#define USE_BUMPMAP":"",t.normalMap?"#define USE_NORMALMAP":"",t.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",t.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",t.displacementMap?"#define USE_DISPLACEMENTMAP":"",t.emissiveMap?"#define USE_EMISSIVEMAP":"",t.anisotropy?"#define USE_ANISOTROPY":"",t.anisotropyMap?"#define USE_ANISOTROPYMAP":"",t.clearcoatMap?"#define USE_CLEARCOATMAP":"",t.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",t.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",t.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",t.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",t.specularMap?"#define USE_SPECULARMAP":"",t.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",t.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",t.roughnessMap?"#define USE_ROUGHNESSMAP":"",t.metalnessMap?"#define USE_METALNESSMAP":"",t.alphaMap?"#define USE_ALPHAMAP":"",t.alphaHash?"#define USE_ALPHAHASH":"",t.transmission?"#define USE_TRANSMISSION":"",t.transmissionMap?"#define USE_TRANSMISSIONMAP":"",t.thicknessMap?"#define USE_THICKNESSMAP":"",t.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",t.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",t.mapUv?"#define MAP_UV "+t.mapUv:"",t.alphaMapUv?"#define ALPHAMAP_UV "+t.alphaMapUv:"",t.lightMapUv?"#define LIGHTMAP_UV "+t.lightMapUv:"",t.aoMapUv?"#define AOMAP_UV "+t.aoMapUv:"",t.emissiveMapUv?"#define EMISSIVEMAP_UV "+t.emissiveMapUv:"",t.bumpMapUv?"#define BUMPMAP_UV "+t.bumpMapUv:"",t.normalMapUv?"#define NORMALMAP_UV "+t.normalMapUv:"",t.displacementMapUv?"#define DISPLACEMENTMAP_UV "+t.displacementMapUv:"",t.metalnessMapUv?"#define METALNESSMAP_UV "+t.metalnessMapUv:"",t.roughnessMapUv?"#define ROUGHNESSMAP_UV "+t.roughnessMapUv:"",t.anisotropyMapUv?"#define ANISOTROPYMAP_UV "+t.anisotropyMapUv:"",t.clearcoatMapUv?"#define CLEARCOATMAP_UV "+t.clearcoatMapUv:"",t.clearcoatNormalMapUv?"#define CLEARCOAT_NORMALMAP_UV "+t.clearcoatNormalMapUv:"",t.clearcoatRoughnessMapUv?"#define CLEARCOAT_ROUGHNESSMAP_UV "+t.clearcoatRoughnessMapUv:"",t.iridescenceMapUv?"#define IRIDESCENCEMAP_UV "+t.iridescenceMapUv:"",t.iridescenceThicknessMapUv?"#define IRIDESCENCE_THICKNESSMAP_UV "+t.iridescenceThicknessMapUv:"",t.sheenColorMapUv?"#define SHEEN_COLORMAP_UV "+t.sheenColorMapUv:"",t.sheenRoughnessMapUv?"#define SHEEN_ROUGHNESSMAP_UV "+t.sheenRoughnessMapUv:"",t.specularMapUv?"#define SPECULARMAP_UV "+t.specularMapUv:"",t.specularColorMapUv?"#define SPECULAR_COLORMAP_UV "+t.specularColorMapUv:"",t.specularIntensityMapUv?"#define SPECULAR_INTENSITYMAP_UV "+t.specularIntensityMapUv:"",t.transmissionMapUv?"#define TRANSMISSIONMAP_UV "+t.transmissionMapUv:"",t.thicknessMapUv?"#define THICKNESSMAP_UV "+t.thicknessMapUv:"",t.vertexTangents&&t.flatShading===!1?"#define USE_TANGENT":"",t.vertexColors?"#define USE_COLOR":"",t.vertexAlphas?"#define USE_COLOR_ALPHA":"",t.vertexUv1s?"#define USE_UV1":"",t.vertexUv2s?"#define USE_UV2":"",t.vertexUv3s?"#define USE_UV3":"",t.pointsUvs?"#define USE_POINTS_UV":"",t.flatShading?"#define FLAT_SHADED":"",t.skinning?"#define USE_SKINNING":"",t.morphTargets?"#define USE_MORPHTARGETS":"",t.morphNormals&&t.flatShading===!1?"#define USE_MORPHNORMALS":"",t.morphColors?"#define USE_MORPHCOLORS":"",t.morphTargetsCount>0?"#define MORPHTARGETS_TEXTURE_STRIDE "+t.morphTextureStride:"",t.morphTargetsCount>0?"#define MORPHTARGETS_COUNT "+t.morphTargetsCount:"",t.doubleSided?"#define DOUBLE_SIDED":"",t.flipSided?"#define FLIP_SIDED":"",t.shadowMapEnabled?"#define USE_SHADOWMAP":"",t.shadowMapEnabled?"#define "+h:"",t.sizeAttenuation?"#define USE_SIZEATTENUATION":"",t.numLightProbes>0?"#define USE_LIGHT_PROBES":"",t.logarithmicDepthBuffer?"#define USE_LOGDEPTHBUF":"",t.reverseDepthBuffer?"#define USE_REVERSEDEPTHBUF":"","uniform mat4 modelMatrix;","uniform mat4 modelViewMatrix;","uniform mat4 projectionMatrix;","uniform mat4 viewMatrix;","uniform mat3 normalMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;","#ifdef USE_INSTANCING","	attribute mat4 instanceMatrix;","#endif","#ifdef USE_INSTANCING_COLOR","	attribute vec3 instanceColor;","#endif","#ifdef USE_INSTANCING_MORPH","	uniform sampler2D morphTexture;","#endif","attribute vec3 position;","attribute vec3 normal;","attribute vec2 uv;","#ifdef USE_UV1","	attribute vec2 uv1;","#endif","#ifdef USE_UV2","	attribute vec2 uv2;","#endif","#ifdef USE_UV3","	attribute vec2 uv3;","#endif","#ifdef USE_TANGENT","	attribute vec4 tangent;","#endif","#if defined( USE_COLOR_ALPHA )","	attribute vec4 color;","#elif defined( USE_COLOR )","	attribute vec3 color;","#endif","#ifdef USE_SKINNING","	attribute vec4 skinIndex;","	attribute vec4 skinWeight;","#endif",`
`].filter(ca).join(`
`),p=[O0(t),"#define SHADER_TYPE "+t.shaderType,"#define SHADER_NAME "+t.shaderName,E,t.useFog&&t.fog?"#define USE_FOG":"",t.useFog&&t.fogExp2?"#define FOG_EXP2":"",t.alphaToCoverage?"#define ALPHA_TO_COVERAGE":"",t.map?"#define USE_MAP":"",t.matcap?"#define USE_MATCAP":"",t.envMap?"#define USE_ENVMAP":"",t.envMap?"#define "+g:"",t.envMap?"#define "+v:"",t.envMap?"#define "+_:"",y?"#define CUBEUV_TEXEL_WIDTH "+y.texelWidth:"",y?"#define CUBEUV_TEXEL_HEIGHT "+y.texelHeight:"",y?"#define CUBEUV_MAX_MIP "+y.maxMip+".0":"",t.lightMap?"#define USE_LIGHTMAP":"",t.aoMap?"#define USE_AOMAP":"",t.bumpMap?"#define USE_BUMPMAP":"",t.normalMap?"#define USE_NORMALMAP":"",t.normalMapObjectSpace?"#define USE_NORMALMAP_OBJECTSPACE":"",t.normalMapTangentSpace?"#define USE_NORMALMAP_TANGENTSPACE":"",t.emissiveMap?"#define USE_EMISSIVEMAP":"",t.anisotropy?"#define USE_ANISOTROPY":"",t.anisotropyMap?"#define USE_ANISOTROPYMAP":"",t.clearcoat?"#define USE_CLEARCOAT":"",t.clearcoatMap?"#define USE_CLEARCOATMAP":"",t.clearcoatRoughnessMap?"#define USE_CLEARCOAT_ROUGHNESSMAP":"",t.clearcoatNormalMap?"#define USE_CLEARCOAT_NORMALMAP":"",t.dispersion?"#define USE_DISPERSION":"",t.iridescence?"#define USE_IRIDESCENCE":"",t.iridescenceMap?"#define USE_IRIDESCENCEMAP":"",t.iridescenceThicknessMap?"#define USE_IRIDESCENCE_THICKNESSMAP":"",t.specularMap?"#define USE_SPECULARMAP":"",t.specularColorMap?"#define USE_SPECULAR_COLORMAP":"",t.specularIntensityMap?"#define USE_SPECULAR_INTENSITYMAP":"",t.roughnessMap?"#define USE_ROUGHNESSMAP":"",t.metalnessMap?"#define USE_METALNESSMAP":"",t.alphaMap?"#define USE_ALPHAMAP":"",t.alphaTest?"#define USE_ALPHATEST":"",t.alphaHash?"#define USE_ALPHAHASH":"",t.sheen?"#define USE_SHEEN":"",t.sheenColorMap?"#define USE_SHEEN_COLORMAP":"",t.sheenRoughnessMap?"#define USE_SHEEN_ROUGHNESSMAP":"",t.transmission?"#define USE_TRANSMISSION":"",t.transmissionMap?"#define USE_TRANSMISSIONMAP":"",t.thicknessMap?"#define USE_THICKNESSMAP":"",t.vertexTangents&&t.flatShading===!1?"#define USE_TANGENT":"",t.vertexColors||t.instancingColor||t.batchingColor?"#define USE_COLOR":"",t.vertexAlphas?"#define USE_COLOR_ALPHA":"",t.vertexUv1s?"#define USE_UV1":"",t.vertexUv2s?"#define USE_UV2":"",t.vertexUv3s?"#define USE_UV3":"",t.pointsUvs?"#define USE_POINTS_UV":"",t.gradientMap?"#define USE_GRADIENTMAP":"",t.flatShading?"#define FLAT_SHADED":"",t.doubleSided?"#define DOUBLE_SIDED":"",t.flipSided?"#define FLIP_SIDED":"",t.shadowMapEnabled?"#define USE_SHADOWMAP":"",t.shadowMapEnabled?"#define "+h:"",t.premultipliedAlpha?"#define PREMULTIPLIED_ALPHA":"",t.numLightProbes>0?"#define USE_LIGHT_PROBES":"",t.decodeVideoTexture?"#define DECODE_VIDEO_TEXTURE":"",t.decodeVideoTextureEmissive?"#define DECODE_VIDEO_TEXTURE_EMISSIVE":"",t.logarithmicDepthBuffer?"#define USE_LOGDEPTHBUF":"",t.reverseDepthBuffer?"#define USE_REVERSEDEPTHBUF":"","uniform mat4 viewMatrix;","uniform vec3 cameraPosition;","uniform bool isOrthographic;",t.toneMapping!==Ur?"#define TONE_MAPPING":"",t.toneMapping!==Ur?mt.tonemapping_pars_fragment:"",t.toneMapping!==Ur?rw("toneMapping",t.toneMapping):"",t.dithering?"#define DITHERING":"",t.opaque?"#define OPAQUE":"",mt.colorspace_pars_fragment,iw("linearToOutputTexel",t.outputColorSpace),sw(),t.useDepthPacking?"#define DEPTH_PACKING "+t.depthPacking:"",`
`].filter(ca).join(`
`)),d=kh(d),d=D0(d,t),d=I0(d,t),u=kh(u),u=D0(u,t),u=I0(u,t),d=U0(d),u=U0(u),t.isRawShaderMaterial!==!0&&(N=`#version 300 es
`,S=[M,"#define attribute in","#define varying out","#define texture2D texture"].join(`
`)+`
`+S,p=["#define varying in",t.glslVersion===qm?"":"layout(location = 0) out highp vec4 pc_fragColor;",t.glslVersion===qm?"":"#define gl_FragColor pc_fragColor","#define gl_FragDepthEXT gl_FragDepth","#define texture2D texture","#define textureCube texture","#define texture2DProj textureProj","#define texture2DLodEXT textureLod","#define texture2DProjLodEXT textureProjLod","#define textureCubeLodEXT textureLod","#define texture2DGradEXT textureGrad","#define texture2DProjGradEXT textureProjGrad","#define textureCubeGradEXT textureGrad"].join(`
`)+`
`+p);const C=N+S+d,T=N+p+u,B=N0(o,o.VERTEX_SHADER,C),O=N0(o,o.FRAGMENT_SHADER,T);o.attachShader(w,B),o.attachShader(w,O),t.index0AttributeName!==void 0?o.bindAttribLocation(w,0,t.index0AttributeName):t.morphTargets===!0&&o.bindAttribLocation(w,0,"position"),o.linkProgram(w);function I(z){if(s.debug.checkShaderErrors){const ee=o.getProgramInfoLog(w).trim(),q=o.getShaderInfoLog(B).trim(),le=o.getShaderInfoLog(O).trim();let he=!0,se=!0;if(o.getProgramParameter(w,o.LINK_STATUS)===!1)if(he=!1,typeof s.debug.onShaderError=="function")s.debug.onShaderError(o,w,B,O);else{const ue=L0(o,B,"vertex"),j=L0(o,O,"fragment");console.error("THREE.WebGLProgram: Shader Error "+o.getError()+" - VALIDATE_STATUS "+o.getProgramParameter(w,o.VALIDATE_STATUS)+`

Material Name: `+z.name+`
Material Type: `+z.type+`

Program Info Log: `+ee+`
`+ue+`
`+j)}else ee!==""?console.warn("THREE.WebGLProgram: Program Info Log:",ee):(q===""||le==="")&&(se=!1);se&&(z.diagnostics={runnable:he,programLog:ee,vertexShader:{log:q,prefix:S},fragmentShader:{log:le,prefix:p}})}o.deleteShader(B),o.deleteShader(O),U=new fc(o,w),P=lw(o,w)}let U;this.getUniforms=function(){return U===void 0&&I(this),U};let P;this.getAttributes=function(){return P===void 0&&I(this),P};let b=t.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return b===!1&&(b=o.getProgramParameter(w,QE)),b},this.destroy=function(){r.releaseStatesOfProgram(this),o.deleteProgram(w),this.program=void 0},this.type=t.shaderType,this.name=t.shaderName,this.id=ew++,this.cacheKey=e,this.usedTimes=1,this.program=w,this.vertexShader=B,this.fragmentShader=O,this}let yw=0;class Sw{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(e){const t=e.vertexShader,r=e.fragmentShader,o=this._getShaderStage(t),l=this._getShaderStage(r),d=this._getShaderCacheForMaterial(e);return d.has(o)===!1&&(d.add(o),o.usedTimes++),d.has(l)===!1&&(d.add(l),l.usedTimes++),this}remove(e){const t=this.materialCache.get(e);for(const r of t)r.usedTimes--,r.usedTimes===0&&this.shaderCache.delete(r.code);return this.materialCache.delete(e),this}getVertexShaderID(e){return this._getShaderStage(e.vertexShader).id}getFragmentShaderID(e){return this._getShaderStage(e.fragmentShader).id}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(e){const t=this.materialCache;let r=t.get(e);return r===void 0&&(r=new Set,t.set(e,r)),r}_getShaderStage(e){const t=this.shaderCache;let r=t.get(e);return r===void 0&&(r=new Mw(e),t.set(e,r)),r}}class Mw{constructor(e){this.id=yw++,this.code=e,this.usedTimes=0}}function Ew(s,e,t,r,o,l,d){const u=new ef,h=new Sw,g=new Set,v=[],_=o.logarithmicDepthBuffer,y=o.vertexTextures;let M=o.precision;const E={MeshDepthMaterial:"depth",MeshDistanceMaterial:"distanceRGBA",MeshNormalMaterial:"normal",MeshBasicMaterial:"basic",MeshLambertMaterial:"lambert",MeshPhongMaterial:"phong",MeshToonMaterial:"toon",MeshStandardMaterial:"physical",MeshPhysicalMaterial:"physical",MeshMatcapMaterial:"matcap",LineBasicMaterial:"basic",LineDashedMaterial:"dashed",PointsMaterial:"points",ShadowMaterial:"shadow",SpriteMaterial:"sprite"};function w(P){return g.add(P),P===0?"uv":`uv${P}`}function S(P,b,z,ee,q){const le=ee.fog,he=q.geometry,se=P.isMeshStandardMaterial?ee.environment:null,ue=(P.isMeshStandardMaterial?t:e).get(P.envMap||se),j=ue&&ue.mapping===wc?ue.image.height:null,de=E[P.type];P.precision!==null&&(M=o.getMaxPrecision(P.precision),M!==P.precision&&console.warn("THREE.WebGLProgram.getParameters:",P.precision,"not supported, using",M,"instead."));const oe=he.morphAttributes.position||he.morphAttributes.normal||he.morphAttributes.color,F=oe!==void 0?oe.length:0;let re=0;he.morphAttributes.position!==void 0&&(re=1),he.morphAttributes.normal!==void 0&&(re=2),he.morphAttributes.color!==void 0&&(re=3);let Re,Z,ce,ge;if(de){const bt=Pi[de];Re=bt.vertexShader,Z=bt.fragmentShader}else Re=P.vertexShader,Z=P.fragmentShader,h.update(P),ce=h.getVertexShaderID(P),ge=h.getFragmentShaderID(P);const fe=s.getRenderTarget(),Ae=s.state.buffers.depth.getReversed(),be=q.isInstancedMesh===!0,We=q.isBatchedMesh===!0,wt=!!P.map,gt=!!P.matcap,Lt=!!ue,X=!!P.aoMap,qt=!!P.lightMap,pt=!!P.bumpMap,ht=!!P.normalMap,Je=!!P.displacementMap,Dt=!!P.emissiveMap,Ze=!!P.metalnessMap,D=!!P.roughnessMap,R=P.anisotropy>0,Q=P.clearcoat>0,xe=P.dispersion>0,_e=P.iridescence>0,pe=P.sheen>0,Xe=P.transmission>0,Ne=R&&!!P.anisotropyMap,Fe=Q&&!!P.clearcoatMap,xt=Q&&!!P.clearcoatNormalMap,Me=Q&&!!P.clearcoatRoughnessMap,Be=_e&&!!P.iridescenceMap,tt=_e&&!!P.iridescenceThicknessMap,it=pe&&!!P.sheenColorMap,He=pe&&!!P.sheenRoughnessMap,yt=!!P.specularMap,lt=!!P.specularColorMap,Pt=!!P.specularIntensityMap,W=Xe&&!!P.transmissionMap,Pe=Xe&&!!P.thicknessMap,ae=!!P.gradientMap,me=!!P.alphaMap,Ue=P.alphaTest>0,Ie=!!P.alphaHash,ct=!!P.extensions;let Ht=Ur;P.toneMapped&&(fe===null||fe.isXRRenderTarget===!0)&&(Ht=s.toneMapping);const rn={shaderID:de,shaderType:P.type,shaderName:P.name,vertexShader:Re,fragmentShader:Z,defines:P.defines,customVertexShaderID:ce,customFragmentShaderID:ge,isRawShaderMaterial:P.isRawShaderMaterial===!0,glslVersion:P.glslVersion,precision:M,batching:We,batchingColor:We&&q._colorsTexture!==null,instancing:be,instancingColor:be&&q.instanceColor!==null,instancingMorph:be&&q.morphTexture!==null,supportsVertexTextures:y,outputColorSpace:fe===null?s.outputColorSpace:fe.isXRRenderTarget===!0?fe.texture.colorSpace:yo,alphaToCoverage:!!P.alphaToCoverage,map:wt,matcap:gt,envMap:Lt,envMapMode:Lt&&ue.mapping,envMapCubeUVHeight:j,aoMap:X,lightMap:qt,bumpMap:pt,normalMap:ht,displacementMap:y&&Je,emissiveMap:Dt,normalMapObjectSpace:ht&&P.normalMapType===Ny,normalMapTangentSpace:ht&&P.normalMapType===Og,metalnessMap:Ze,roughnessMap:D,anisotropy:R,anisotropyMap:Ne,clearcoat:Q,clearcoatMap:Fe,clearcoatNormalMap:xt,clearcoatRoughnessMap:Me,dispersion:xe,iridescence:_e,iridescenceMap:Be,iridescenceThicknessMap:tt,sheen:pe,sheenColorMap:it,sheenRoughnessMap:He,specularMap:yt,specularColorMap:lt,specularIntensityMap:Pt,transmission:Xe,transmissionMap:W,thicknessMap:Pe,gradientMap:ae,opaque:P.transparent===!1&&P.blending===co&&P.alphaToCoverage===!1,alphaMap:me,alphaTest:Ue,alphaHash:Ie,combine:P.combine,mapUv:wt&&w(P.map.channel),aoMapUv:X&&w(P.aoMap.channel),lightMapUv:qt&&w(P.lightMap.channel),bumpMapUv:pt&&w(P.bumpMap.channel),normalMapUv:ht&&w(P.normalMap.channel),displacementMapUv:Je&&w(P.displacementMap.channel),emissiveMapUv:Dt&&w(P.emissiveMap.channel),metalnessMapUv:Ze&&w(P.metalnessMap.channel),roughnessMapUv:D&&w(P.roughnessMap.channel),anisotropyMapUv:Ne&&w(P.anisotropyMap.channel),clearcoatMapUv:Fe&&w(P.clearcoatMap.channel),clearcoatNormalMapUv:xt&&w(P.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:Me&&w(P.clearcoatRoughnessMap.channel),iridescenceMapUv:Be&&w(P.iridescenceMap.channel),iridescenceThicknessMapUv:tt&&w(P.iridescenceThicknessMap.channel),sheenColorMapUv:it&&w(P.sheenColorMap.channel),sheenRoughnessMapUv:He&&w(P.sheenRoughnessMap.channel),specularMapUv:yt&&w(P.specularMap.channel),specularColorMapUv:lt&&w(P.specularColorMap.channel),specularIntensityMapUv:Pt&&w(P.specularIntensityMap.channel),transmissionMapUv:W&&w(P.transmissionMap.channel),thicknessMapUv:Pe&&w(P.thicknessMap.channel),alphaMapUv:me&&w(P.alphaMap.channel),vertexTangents:!!he.attributes.tangent&&(ht||R),vertexColors:P.vertexColors,vertexAlphas:P.vertexColors===!0&&!!he.attributes.color&&he.attributes.color.itemSize===4,pointsUvs:q.isPoints===!0&&!!he.attributes.uv&&(wt||me),fog:!!le,useFog:P.fog===!0,fogExp2:!!le&&le.isFogExp2,flatShading:P.flatShading===!0,sizeAttenuation:P.sizeAttenuation===!0,logarithmicDepthBuffer:_,reverseDepthBuffer:Ae,skinning:q.isSkinnedMesh===!0,morphTargets:he.morphAttributes.position!==void 0,morphNormals:he.morphAttributes.normal!==void 0,morphColors:he.morphAttributes.color!==void 0,morphTargetsCount:F,morphTextureStride:re,numDirLights:b.directional.length,numPointLights:b.point.length,numSpotLights:b.spot.length,numSpotLightMaps:b.spotLightMap.length,numRectAreaLights:b.rectArea.length,numHemiLights:b.hemi.length,numDirLightShadows:b.directionalShadowMap.length,numPointLightShadows:b.pointShadowMap.length,numSpotLightShadows:b.spotShadowMap.length,numSpotLightShadowsWithMaps:b.numSpotLightShadowsWithMaps,numLightProbes:b.numLightProbes,numClippingPlanes:d.numPlanes,numClipIntersection:d.numIntersection,dithering:P.dithering,shadowMapEnabled:s.shadowMap.enabled&&z.length>0,shadowMapType:s.shadowMap.type,toneMapping:Ht,decodeVideoTexture:wt&&P.map.isVideoTexture===!0&&At.getTransfer(P.map.colorSpace)===Ut,decodeVideoTextureEmissive:Dt&&P.emissiveMap.isVideoTexture===!0&&At.getTransfer(P.emissiveMap.colorSpace)===Ut,premultipliedAlpha:P.premultipliedAlpha,doubleSided:P.side===Zn,flipSided:P.side===Gn,useDepthPacking:P.depthPacking>=0,depthPacking:P.depthPacking||0,index0AttributeName:P.index0AttributeName,extensionClipCullDistance:ct&&P.extensions.clipCullDistance===!0&&r.has("WEBGL_clip_cull_distance"),extensionMultiDraw:(ct&&P.extensions.multiDraw===!0||We)&&r.has("WEBGL_multi_draw"),rendererExtensionParallelShaderCompile:r.has("KHR_parallel_shader_compile"),customProgramCacheKey:P.customProgramCacheKey()};return rn.vertexUv1s=g.has(1),rn.vertexUv2s=g.has(2),rn.vertexUv3s=g.has(3),g.clear(),rn}function p(P){const b=[];if(P.shaderID?b.push(P.shaderID):(b.push(P.customVertexShaderID),b.push(P.customFragmentShaderID)),P.defines!==void 0)for(const z in P.defines)b.push(z),b.push(P.defines[z]);return P.isRawShaderMaterial===!1&&(N(b,P),C(b,P),b.push(s.outputColorSpace)),b.push(P.customProgramCacheKey),b.join()}function N(P,b){P.push(b.precision),P.push(b.outputColorSpace),P.push(b.envMapMode),P.push(b.envMapCubeUVHeight),P.push(b.mapUv),P.push(b.alphaMapUv),P.push(b.lightMapUv),P.push(b.aoMapUv),P.push(b.bumpMapUv),P.push(b.normalMapUv),P.push(b.displacementMapUv),P.push(b.emissiveMapUv),P.push(b.metalnessMapUv),P.push(b.roughnessMapUv),P.push(b.anisotropyMapUv),P.push(b.clearcoatMapUv),P.push(b.clearcoatNormalMapUv),P.push(b.clearcoatRoughnessMapUv),P.push(b.iridescenceMapUv),P.push(b.iridescenceThicknessMapUv),P.push(b.sheenColorMapUv),P.push(b.sheenRoughnessMapUv),P.push(b.specularMapUv),P.push(b.specularColorMapUv),P.push(b.specularIntensityMapUv),P.push(b.transmissionMapUv),P.push(b.thicknessMapUv),P.push(b.combine),P.push(b.fogExp2),P.push(b.sizeAttenuation),P.push(b.morphTargetsCount),P.push(b.morphAttributeCount),P.push(b.numDirLights),P.push(b.numPointLights),P.push(b.numSpotLights),P.push(b.numSpotLightMaps),P.push(b.numHemiLights),P.push(b.numRectAreaLights),P.push(b.numDirLightShadows),P.push(b.numPointLightShadows),P.push(b.numSpotLightShadows),P.push(b.numSpotLightShadowsWithMaps),P.push(b.numLightProbes),P.push(b.shadowMapType),P.push(b.toneMapping),P.push(b.numClippingPlanes),P.push(b.numClipIntersection),P.push(b.depthPacking)}function C(P,b){u.disableAll(),b.supportsVertexTextures&&u.enable(0),b.instancing&&u.enable(1),b.instancingColor&&u.enable(2),b.instancingMorph&&u.enable(3),b.matcap&&u.enable(4),b.envMap&&u.enable(5),b.normalMapObjectSpace&&u.enable(6),b.normalMapTangentSpace&&u.enable(7),b.clearcoat&&u.enable(8),b.iridescence&&u.enable(9),b.alphaTest&&u.enable(10),b.vertexColors&&u.enable(11),b.vertexAlphas&&u.enable(12),b.vertexUv1s&&u.enable(13),b.vertexUv2s&&u.enable(14),b.vertexUv3s&&u.enable(15),b.vertexTangents&&u.enable(16),b.anisotropy&&u.enable(17),b.alphaHash&&u.enable(18),b.batching&&u.enable(19),b.dispersion&&u.enable(20),b.batchingColor&&u.enable(21),P.push(u.mask),u.disableAll(),b.fog&&u.enable(0),b.useFog&&u.enable(1),b.flatShading&&u.enable(2),b.logarithmicDepthBuffer&&u.enable(3),b.reverseDepthBuffer&&u.enable(4),b.skinning&&u.enable(5),b.morphTargets&&u.enable(6),b.morphNormals&&u.enable(7),b.morphColors&&u.enable(8),b.premultipliedAlpha&&u.enable(9),b.shadowMapEnabled&&u.enable(10),b.doubleSided&&u.enable(11),b.flipSided&&u.enable(12),b.useDepthPacking&&u.enable(13),b.dithering&&u.enable(14),b.transmission&&u.enable(15),b.sheen&&u.enable(16),b.opaque&&u.enable(17),b.pointsUvs&&u.enable(18),b.decodeVideoTexture&&u.enable(19),b.decodeVideoTextureEmissive&&u.enable(20),b.alphaToCoverage&&u.enable(21),P.push(u.mask)}function T(P){const b=E[P.type];let z;if(b){const ee=Pi[b];z=o1.clone(ee.uniforms)}else z=P.uniforms;return z}function B(P,b){let z;for(let ee=0,q=v.length;ee<q;ee++){const le=v[ee];if(le.cacheKey===b){z=le,++z.usedTimes;break}}return z===void 0&&(z=new _w(s,b,P,l),v.push(z)),z}function O(P){if(--P.usedTimes===0){const b=v.indexOf(P);v[b]=v[v.length-1],v.pop(),P.destroy()}}function I(P){h.remove(P)}function U(){h.dispose()}return{getParameters:S,getProgramCacheKey:p,getUniforms:T,acquireProgram:B,releaseProgram:O,releaseShaderCache:I,programs:v,dispose:U}}function ww(){let s=new WeakMap;function e(d){return s.has(d)}function t(d){let u=s.get(d);return u===void 0&&(u={},s.set(d,u)),u}function r(d){s.delete(d)}function o(d,u,h){s.get(d)[u]=h}function l(){s=new WeakMap}return{has:e,get:t,remove:r,update:o,dispose:l}}function bw(s,e){return s.groupOrder!==e.groupOrder?s.groupOrder-e.groupOrder:s.renderOrder!==e.renderOrder?s.renderOrder-e.renderOrder:s.material.id!==e.material.id?s.material.id-e.material.id:s.z!==e.z?s.z-e.z:s.id-e.id}function k0(s,e){return s.groupOrder!==e.groupOrder?s.groupOrder-e.groupOrder:s.renderOrder!==e.renderOrder?s.renderOrder-e.renderOrder:s.z!==e.z?e.z-s.z:s.id-e.id}function F0(){const s=[];let e=0;const t=[],r=[],o=[];function l(){e=0,t.length=0,r.length=0,o.length=0}function d(_,y,M,E,w,S){let p=s[e];return p===void 0?(p={id:_.id,object:_,geometry:y,material:M,groupOrder:E,renderOrder:_.renderOrder,z:w,group:S},s[e]=p):(p.id=_.id,p.object=_,p.geometry=y,p.material=M,p.groupOrder=E,p.renderOrder=_.renderOrder,p.z=w,p.group=S),e++,p}function u(_,y,M,E,w,S){const p=d(_,y,M,E,w,S);M.transmission>0?r.push(p):M.transparent===!0?o.push(p):t.push(p)}function h(_,y,M,E,w,S){const p=d(_,y,M,E,w,S);M.transmission>0?r.unshift(p):M.transparent===!0?o.unshift(p):t.unshift(p)}function g(_,y){t.length>1&&t.sort(_||bw),r.length>1&&r.sort(y||k0),o.length>1&&o.sort(y||k0)}function v(){for(let _=e,y=s.length;_<y;_++){const M=s[_];if(M.id===null)break;M.id=null,M.object=null,M.geometry=null,M.material=null,M.group=null}}return{opaque:t,transmissive:r,transparent:o,init:l,push:u,unshift:h,finish:v,sort:g}}function Tw(){let s=new WeakMap;function e(r,o){const l=s.get(r);let d;return l===void 0?(d=new F0,s.set(r,[d])):o>=l.length?(d=new F0,l.push(d)):d=l[o],d}function t(){s=new WeakMap}return{get:e,dispose:t}}function Aw(){const s={};return{get:function(e){if(s[e.id]!==void 0)return s[e.id];let t;switch(e.type){case"DirectionalLight":t={direction:new V,color:new _t};break;case"SpotLight":t={position:new V,direction:new V,color:new _t,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case"PointLight":t={position:new V,color:new _t,distance:0,decay:0};break;case"HemisphereLight":t={direction:new V,skyColor:new _t,groundColor:new _t};break;case"RectAreaLight":t={color:new _t,position:new V,halfWidth:new V,halfHeight:new V};break}return s[e.id]=t,t}}}function Cw(){const s={};return{get:function(e){if(s[e.id]!==void 0)return s[e.id];let t;switch(e.type){case"DirectionalLight":t={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ce};break;case"SpotLight":t={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ce};break;case"PointLight":t={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new Ce,shadowCameraNear:1,shadowCameraFar:1e3};break}return s[e.id]=t,t}}}let Rw=0;function Nw(s,e){return(e.castShadow?2:0)-(s.castShadow?2:0)+(e.map?1:0)-(s.map?1:0)}function Pw(s){const e=new Aw,t=Cw(),r={version:0,hash:{directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let g=0;g<9;g++)r.probe.push(new V);const o=new V,l=new Bt,d=new Bt;function u(g){let v=0,_=0,y=0;for(let P=0;P<9;P++)r.probe[P].set(0,0,0);let M=0,E=0,w=0,S=0,p=0,N=0,C=0,T=0,B=0,O=0,I=0;g.sort(Nw);for(let P=0,b=g.length;P<b;P++){const z=g[P],ee=z.color,q=z.intensity,le=z.distance,he=z.shadow&&z.shadow.map?z.shadow.map.texture:null;if(z.isAmbientLight)v+=ee.r*q,_+=ee.g*q,y+=ee.b*q;else if(z.isLightProbe){for(let se=0;se<9;se++)r.probe[se].addScaledVector(z.sh.coefficients[se],q);I++}else if(z.isDirectionalLight){const se=e.get(z);if(se.color.copy(z.color).multiplyScalar(z.intensity),z.castShadow){const ue=z.shadow,j=t.get(z);j.shadowIntensity=ue.intensity,j.shadowBias=ue.bias,j.shadowNormalBias=ue.normalBias,j.shadowRadius=ue.radius,j.shadowMapSize=ue.mapSize,r.directionalShadow[M]=j,r.directionalShadowMap[M]=he,r.directionalShadowMatrix[M]=z.shadow.matrix,N++}r.directional[M]=se,M++}else if(z.isSpotLight){const se=e.get(z);se.position.setFromMatrixPosition(z.matrixWorld),se.color.copy(ee).multiplyScalar(q),se.distance=le,se.coneCos=Math.cos(z.angle),se.penumbraCos=Math.cos(z.angle*(1-z.penumbra)),se.decay=z.decay,r.spot[w]=se;const ue=z.shadow;if(z.map&&(r.spotLightMap[B]=z.map,B++,ue.updateMatrices(z),z.castShadow&&O++),r.spotLightMatrix[w]=ue.matrix,z.castShadow){const j=t.get(z);j.shadowIntensity=ue.intensity,j.shadowBias=ue.bias,j.shadowNormalBias=ue.normalBias,j.shadowRadius=ue.radius,j.shadowMapSize=ue.mapSize,r.spotShadow[w]=j,r.spotShadowMap[w]=he,T++}w++}else if(z.isRectAreaLight){const se=e.get(z);se.color.copy(ee).multiplyScalar(q),se.halfWidth.set(z.width*.5,0,0),se.halfHeight.set(0,z.height*.5,0),r.rectArea[S]=se,S++}else if(z.isPointLight){const se=e.get(z);if(se.color.copy(z.color).multiplyScalar(z.intensity),se.distance=z.distance,se.decay=z.decay,z.castShadow){const ue=z.shadow,j=t.get(z);j.shadowIntensity=ue.intensity,j.shadowBias=ue.bias,j.shadowNormalBias=ue.normalBias,j.shadowRadius=ue.radius,j.shadowMapSize=ue.mapSize,j.shadowCameraNear=ue.camera.near,j.shadowCameraFar=ue.camera.far,r.pointShadow[E]=j,r.pointShadowMap[E]=he,r.pointShadowMatrix[E]=z.shadow.matrix,C++}r.point[E]=se,E++}else if(z.isHemisphereLight){const se=e.get(z);se.skyColor.copy(z.color).multiplyScalar(q),se.groundColor.copy(z.groundColor).multiplyScalar(q),r.hemi[p]=se,p++}}S>0&&(s.has("OES_texture_float_linear")===!0?(r.rectAreaLTC1=De.LTC_FLOAT_1,r.rectAreaLTC2=De.LTC_FLOAT_2):(r.rectAreaLTC1=De.LTC_HALF_1,r.rectAreaLTC2=De.LTC_HALF_2)),r.ambient[0]=v,r.ambient[1]=_,r.ambient[2]=y;const U=r.hash;(U.directionalLength!==M||U.pointLength!==E||U.spotLength!==w||U.rectAreaLength!==S||U.hemiLength!==p||U.numDirectionalShadows!==N||U.numPointShadows!==C||U.numSpotShadows!==T||U.numSpotMaps!==B||U.numLightProbes!==I)&&(r.directional.length=M,r.spot.length=w,r.rectArea.length=S,r.point.length=E,r.hemi.length=p,r.directionalShadow.length=N,r.directionalShadowMap.length=N,r.pointShadow.length=C,r.pointShadowMap.length=C,r.spotShadow.length=T,r.spotShadowMap.length=T,r.directionalShadowMatrix.length=N,r.pointShadowMatrix.length=C,r.spotLightMatrix.length=T+B-O,r.spotLightMap.length=B,r.numSpotLightShadowsWithMaps=O,r.numLightProbes=I,U.directionalLength=M,U.pointLength=E,U.spotLength=w,U.rectAreaLength=S,U.hemiLength=p,U.numDirectionalShadows=N,U.numPointShadows=C,U.numSpotShadows=T,U.numSpotMaps=B,U.numLightProbes=I,r.version=Rw++)}function h(g,v){let _=0,y=0,M=0,E=0,w=0;const S=v.matrixWorldInverse;for(let p=0,N=g.length;p<N;p++){const C=g[p];if(C.isDirectionalLight){const T=r.directional[_];T.direction.setFromMatrixPosition(C.matrixWorld),o.setFromMatrixPosition(C.target.matrixWorld),T.direction.sub(o),T.direction.transformDirection(S),_++}else if(C.isSpotLight){const T=r.spot[M];T.position.setFromMatrixPosition(C.matrixWorld),T.position.applyMatrix4(S),T.direction.setFromMatrixPosition(C.matrixWorld),o.setFromMatrixPosition(C.target.matrixWorld),T.direction.sub(o),T.direction.transformDirection(S),M++}else if(C.isRectAreaLight){const T=r.rectArea[E];T.position.setFromMatrixPosition(C.matrixWorld),T.position.applyMatrix4(S),d.identity(),l.copy(C.matrixWorld),l.premultiply(S),d.extractRotation(l),T.halfWidth.set(C.width*.5,0,0),T.halfHeight.set(0,C.height*.5,0),T.halfWidth.applyMatrix4(d),T.halfHeight.applyMatrix4(d),E++}else if(C.isPointLight){const T=r.point[y];T.position.setFromMatrixPosition(C.matrixWorld),T.position.applyMatrix4(S),y++}else if(C.isHemisphereLight){const T=r.hemi[w];T.direction.setFromMatrixPosition(C.matrixWorld),T.direction.transformDirection(S),w++}}}return{setup:u,setupView:h,state:r}}function z0(s){const e=new Pw(s),t=[],r=[];function o(v){g.camera=v,t.length=0,r.length=0}function l(v){t.push(v)}function d(v){r.push(v)}function u(){e.setup(t)}function h(v){e.setupView(t,v)}const g={lightsArray:t,shadowsArray:r,camera:null,lights:e,transmissionRenderTarget:{}};return{init:o,state:g,setupLights:u,setupLightsView:h,pushLight:l,pushShadow:d}}function Lw(s){let e=new WeakMap;function t(o,l=0){const d=e.get(o);let u;return d===void 0?(u=new z0(s),e.set(o,[u])):l>=d.length?(u=new z0(s),d.push(u)):u=d[l],u}function r(){e=new WeakMap}return{get:t,dispose:r}}class Dw extends gs{static get type(){return"MeshDepthMaterial"}constructor(e){super(),this.isMeshDepthMaterial=!0,this.depthPacking=Cy,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(e)}copy(e){return super.copy(e),this.depthPacking=e.depthPacking,this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this}}class Iw extends gs{static get type(){return"MeshDistanceMaterial"}constructor(e){super(),this.isMeshDistanceMaterial=!0,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(e)}copy(e){return super.copy(e),this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this}}const Uw=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,Ow=`uniform sampler2D shadow_pass;
uniform vec2 resolution;
uniform float radius;
#include <packing>
void main() {
	const float samples = float( VSM_SAMPLES );
	float mean = 0.0;
	float squared_mean = 0.0;
	float uvStride = samples <= 1.0 ? 0.0 : 2.0 / ( samples - 1.0 );
	float uvStart = samples <= 1.0 ? 0.0 : - 1.0;
	for ( float i = 0.0; i < samples; i ++ ) {
		float uvOffset = uvStart + i * uvStride;
		#ifdef HORIZONTAL_PASS
			vec2 distribution = unpackRGBATo2Half( texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( uvOffset, 0.0 ) * radius ) / resolution ) );
			mean += distribution.x;
			squared_mean += distribution.y * distribution.y + distribution.x * distribution.x;
		#else
			float depth = unpackRGBAToDepth( texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( 0.0, uvOffset ) * radius ) / resolution ) );
			mean += depth;
			squared_mean += depth * depth;
		#endif
	}
	mean = mean / samples;
	squared_mean = squared_mean / samples;
	float std_dev = sqrt( squared_mean - mean * mean );
	gl_FragColor = pack2HalfToRGBA( vec2( mean, std_dev ) );
}`;function kw(s,e,t){let r=new tf;const o=new Ce,l=new Ce,d=new Jt,u=new Dw({depthPacking:Ry}),h=new Iw,g={},v=t.maxTextureSize,_={[kr]:Gn,[Gn]:kr,[Zn]:Zn},y=new Fr({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new Ce},radius:{value:4}},vertexShader:Uw,fragmentShader:Ow}),M=y.clone();M.defines.HORIZONTAL_PASS=1;const E=new An;E.setAttribute("position",new wi(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));const w=new vt(E,y),S=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=Sg;let p=this.type;this.render=function(O,I,U){if(S.enabled===!1||S.autoUpdate===!1&&S.needsUpdate===!1||O.length===0)return;const P=s.getRenderTarget(),b=s.getActiveCubeFace(),z=s.getActiveMipmapLevel(),ee=s.state;ee.setBlending(Ir),ee.buffers.color.setClear(1,1,1,1),ee.buffers.depth.setTest(!0),ee.setScissorTest(!1);const q=p!==Ji&&this.type===Ji,le=p===Ji&&this.type!==Ji;for(let he=0,se=O.length;he<se;he++){const ue=O[he],j=ue.shadow;if(j===void 0){console.warn("THREE.WebGLShadowMap:",ue,"has no shadow.");continue}if(j.autoUpdate===!1&&j.needsUpdate===!1)continue;o.copy(j.mapSize);const de=j.getFrameExtents();if(o.multiply(de),l.copy(j.mapSize),(o.x>v||o.y>v)&&(o.x>v&&(l.x=Math.floor(v/de.x),o.x=l.x*de.x,j.mapSize.x=l.x),o.y>v&&(l.y=Math.floor(v/de.y),o.y=l.y*de.y,j.mapSize.y=l.y)),j.map===null||q===!0||le===!0){const F=this.type!==Ji?{minFilter:Ei,magFilter:Ei}:{};j.map!==null&&j.map.dispose(),j.map=new ds(o.x,o.y,F),j.map.texture.name=ue.name+".shadowMap",j.camera.updateProjectionMatrix()}s.setRenderTarget(j.map),s.clear();const oe=j.getViewportCount();for(let F=0;F<oe;F++){const re=j.getViewport(F);d.set(l.x*re.x,l.y*re.y,l.x*re.z,l.y*re.w),ee.viewport(d),j.updateMatrices(ue,F),r=j.getFrustum(),T(I,U,j.camera,ue,this.type)}j.isPointLightShadow!==!0&&this.type===Ji&&N(j,U),j.needsUpdate=!1}p=this.type,S.needsUpdate=!1,s.setRenderTarget(P,b,z)};function N(O,I){const U=e.update(w);y.defines.VSM_SAMPLES!==O.blurSamples&&(y.defines.VSM_SAMPLES=O.blurSamples,M.defines.VSM_SAMPLES=O.blurSamples,y.needsUpdate=!0,M.needsUpdate=!0),O.mapPass===null&&(O.mapPass=new ds(o.x,o.y)),y.uniforms.shadow_pass.value=O.map.texture,y.uniforms.resolution.value=O.mapSize,y.uniforms.radius.value=O.radius,s.setRenderTarget(O.mapPass),s.clear(),s.renderBufferDirect(I,null,U,y,w,null),M.uniforms.shadow_pass.value=O.mapPass.texture,M.uniforms.resolution.value=O.mapSize,M.uniforms.radius.value=O.radius,s.setRenderTarget(O.map),s.clear(),s.renderBufferDirect(I,null,U,M,w,null)}function C(O,I,U,P){let b=null;const z=U.isPointLight===!0?O.customDistanceMaterial:O.customDepthMaterial;if(z!==void 0)b=z;else if(b=U.isPointLight===!0?h:u,s.localClippingEnabled&&I.clipShadows===!0&&Array.isArray(I.clippingPlanes)&&I.clippingPlanes.length!==0||I.displacementMap&&I.displacementScale!==0||I.alphaMap&&I.alphaTest>0||I.map&&I.alphaTest>0){const ee=b.uuid,q=I.uuid;let le=g[ee];le===void 0&&(le={},g[ee]=le);let he=le[q];he===void 0&&(he=b.clone(),le[q]=he,I.addEventListener("dispose",B)),b=he}if(b.visible=I.visible,b.wireframe=I.wireframe,P===Ji?b.side=I.shadowSide!==null?I.shadowSide:I.side:b.side=I.shadowSide!==null?I.shadowSide:_[I.side],b.alphaMap=I.alphaMap,b.alphaTest=I.alphaTest,b.map=I.map,b.clipShadows=I.clipShadows,b.clippingPlanes=I.clippingPlanes,b.clipIntersection=I.clipIntersection,b.displacementMap=I.displacementMap,b.displacementScale=I.displacementScale,b.displacementBias=I.displacementBias,b.wireframeLinewidth=I.wireframeLinewidth,b.linewidth=I.linewidth,U.isPointLight===!0&&b.isMeshDistanceMaterial===!0){const ee=s.properties.get(b);ee.light=U}return b}function T(O,I,U,P,b){if(O.visible===!1)return;if(O.layers.test(I.layers)&&(O.isMesh||O.isLine||O.isPoints)&&(O.castShadow||O.receiveShadow&&b===Ji)&&(!O.frustumCulled||r.intersectsObject(O))){O.modelViewMatrix.multiplyMatrices(U.matrixWorldInverse,O.matrixWorld);const q=e.update(O),le=O.material;if(Array.isArray(le)){const he=q.groups;for(let se=0,ue=he.length;se<ue;se++){const j=he[se],de=le[j.materialIndex];if(de&&de.visible){const oe=C(O,de,P,b);O.onBeforeShadow(s,O,I,U,q,oe,j),s.renderBufferDirect(U,null,q,oe,O,j),O.onAfterShadow(s,O,I,U,q,oe,j)}}}else if(le.visible){const he=C(O,le,P,b);O.onBeforeShadow(s,O,I,U,q,he,null),s.renderBufferDirect(U,null,q,he,O,null),O.onAfterShadow(s,O,I,U,q,he,null)}}const ee=O.children;for(let q=0,le=ee.length;q<le;q++)T(ee[q],I,U,P,b)}function B(O){O.target.removeEventListener("dispose",B);for(const U in g){const P=g[U],b=O.target.uuid;b in P&&(P[b].dispose(),delete P[b])}}}const Fw={[Jd]:Qd,[eh]:ih,[th]:rh,[fo]:nh,[Qd]:Jd,[ih]:eh,[rh]:th,[nh]:fo};function zw(s,e){function t(){let W=!1;const Pe=new Jt;let ae=null;const me=new Jt(0,0,0,0);return{setMask:function(Ue){ae!==Ue&&!W&&(s.colorMask(Ue,Ue,Ue,Ue),ae=Ue)},setLocked:function(Ue){W=Ue},setClear:function(Ue,Ie,ct,Ht,rn){rn===!0&&(Ue*=Ht,Ie*=Ht,ct*=Ht),Pe.set(Ue,Ie,ct,Ht),me.equals(Pe)===!1&&(s.clearColor(Ue,Ie,ct,Ht),me.copy(Pe))},reset:function(){W=!1,ae=null,me.set(-1,0,0,0)}}}function r(){let W=!1,Pe=!1,ae=null,me=null,Ue=null;return{setReversed:function(Ie){if(Pe!==Ie){const ct=e.get("EXT_clip_control");Pe?ct.clipControlEXT(ct.LOWER_LEFT_EXT,ct.ZERO_TO_ONE_EXT):ct.clipControlEXT(ct.LOWER_LEFT_EXT,ct.NEGATIVE_ONE_TO_ONE_EXT);const Ht=Ue;Ue=null,this.setClear(Ht)}Pe=Ie},getReversed:function(){return Pe},setTest:function(Ie){Ie?fe(s.DEPTH_TEST):Ae(s.DEPTH_TEST)},setMask:function(Ie){ae!==Ie&&!W&&(s.depthMask(Ie),ae=Ie)},setFunc:function(Ie){if(Pe&&(Ie=Fw[Ie]),me!==Ie){switch(Ie){case Jd:s.depthFunc(s.NEVER);break;case Qd:s.depthFunc(s.ALWAYS);break;case eh:s.depthFunc(s.LESS);break;case fo:s.depthFunc(s.LEQUAL);break;case th:s.depthFunc(s.EQUAL);break;case nh:s.depthFunc(s.GEQUAL);break;case ih:s.depthFunc(s.GREATER);break;case rh:s.depthFunc(s.NOTEQUAL);break;default:s.depthFunc(s.LEQUAL)}me=Ie}},setLocked:function(Ie){W=Ie},setClear:function(Ie){Ue!==Ie&&(Pe&&(Ie=1-Ie),s.clearDepth(Ie),Ue=Ie)},reset:function(){W=!1,ae=null,me=null,Ue=null,Pe=!1}}}function o(){let W=!1,Pe=null,ae=null,me=null,Ue=null,Ie=null,ct=null,Ht=null,rn=null;return{setTest:function(bt){W||(bt?fe(s.STENCIL_TEST):Ae(s.STENCIL_TEST))},setMask:function(bt){Pe!==bt&&!W&&(s.stencilMask(bt),Pe=bt)},setFunc:function(bt,Un,Cn){(ae!==bt||me!==Un||Ue!==Cn)&&(s.stencilFunc(bt,Un,Cn),ae=bt,me=Un,Ue=Cn)},setOp:function(bt,Un,Cn){(Ie!==bt||ct!==Un||Ht!==Cn)&&(s.stencilOp(bt,Un,Cn),Ie=bt,ct=Un,Ht=Cn)},setLocked:function(bt){W=bt},setClear:function(bt){rn!==bt&&(s.clearStencil(bt),rn=bt)},reset:function(){W=!1,Pe=null,ae=null,me=null,Ue=null,Ie=null,ct=null,Ht=null,rn=null}}}const l=new t,d=new r,u=new o,h=new WeakMap,g=new WeakMap;let v={},_={},y=new WeakMap,M=[],E=null,w=!1,S=null,p=null,N=null,C=null,T=null,B=null,O=null,I=new _t(0,0,0),U=0,P=!1,b=null,z=null,ee=null,q=null,le=null;const he=s.getParameter(s.MAX_COMBINED_TEXTURE_IMAGE_UNITS);let se=!1,ue=0;const j=s.getParameter(s.VERSION);j.indexOf("WebGL")!==-1?(ue=parseFloat(/^WebGL (\d)/.exec(j)[1]),se=ue>=1):j.indexOf("OpenGL ES")!==-1&&(ue=parseFloat(/^OpenGL ES (\d)/.exec(j)[1]),se=ue>=2);let de=null,oe={};const F=s.getParameter(s.SCISSOR_BOX),re=s.getParameter(s.VIEWPORT),Re=new Jt().fromArray(F),Z=new Jt().fromArray(re);function ce(W,Pe,ae,me){const Ue=new Uint8Array(4),Ie=s.createTexture();s.bindTexture(W,Ie),s.texParameteri(W,s.TEXTURE_MIN_FILTER,s.NEAREST),s.texParameteri(W,s.TEXTURE_MAG_FILTER,s.NEAREST);for(let ct=0;ct<ae;ct++)W===s.TEXTURE_3D||W===s.TEXTURE_2D_ARRAY?s.texImage3D(Pe,0,s.RGBA,1,1,me,0,s.RGBA,s.UNSIGNED_BYTE,Ue):s.texImage2D(Pe+ct,0,s.RGBA,1,1,0,s.RGBA,s.UNSIGNED_BYTE,Ue);return Ie}const ge={};ge[s.TEXTURE_2D]=ce(s.TEXTURE_2D,s.TEXTURE_2D,1),ge[s.TEXTURE_CUBE_MAP]=ce(s.TEXTURE_CUBE_MAP,s.TEXTURE_CUBE_MAP_POSITIVE_X,6),ge[s.TEXTURE_2D_ARRAY]=ce(s.TEXTURE_2D_ARRAY,s.TEXTURE_2D_ARRAY,1,1),ge[s.TEXTURE_3D]=ce(s.TEXTURE_3D,s.TEXTURE_3D,1,1),l.setClear(0,0,0,1),d.setClear(1),u.setClear(0),fe(s.DEPTH_TEST),d.setFunc(fo),pt(!1),ht(Gm),fe(s.CULL_FACE),X(Ir);function fe(W){v[W]!==!0&&(s.enable(W),v[W]=!0)}function Ae(W){v[W]!==!1&&(s.disable(W),v[W]=!1)}function be(W,Pe){return _[W]!==Pe?(s.bindFramebuffer(W,Pe),_[W]=Pe,W===s.DRAW_FRAMEBUFFER&&(_[s.FRAMEBUFFER]=Pe),W===s.FRAMEBUFFER&&(_[s.DRAW_FRAMEBUFFER]=Pe),!0):!1}function We(W,Pe){let ae=M,me=!1;if(W){ae=y.get(Pe),ae===void 0&&(ae=[],y.set(Pe,ae));const Ue=W.textures;if(ae.length!==Ue.length||ae[0]!==s.COLOR_ATTACHMENT0){for(let Ie=0,ct=Ue.length;Ie<ct;Ie++)ae[Ie]=s.COLOR_ATTACHMENT0+Ie;ae.length=Ue.length,me=!0}}else ae[0]!==s.BACK&&(ae[0]=s.BACK,me=!0);me&&s.drawBuffers(ae)}function wt(W){return E!==W?(s.useProgram(W),E=W,!0):!1}const gt={[os]:s.FUNC_ADD,[ny]:s.FUNC_SUBTRACT,[iy]:s.FUNC_REVERSE_SUBTRACT};gt[ry]=s.MIN,gt[sy]=s.MAX;const Lt={[oy]:s.ZERO,[ay]:s.ONE,[ly]:s.SRC_COLOR,[Kd]:s.SRC_ALPHA,[py]:s.SRC_ALPHA_SATURATE,[hy]:s.DST_COLOR,[uy]:s.DST_ALPHA,[cy]:s.ONE_MINUS_SRC_COLOR,[Zd]:s.ONE_MINUS_SRC_ALPHA,[fy]:s.ONE_MINUS_DST_COLOR,[dy]:s.ONE_MINUS_DST_ALPHA,[my]:s.CONSTANT_COLOR,[gy]:s.ONE_MINUS_CONSTANT_COLOR,[xy]:s.CONSTANT_ALPHA,[vy]:s.ONE_MINUS_CONSTANT_ALPHA};function X(W,Pe,ae,me,Ue,Ie,ct,Ht,rn,bt){if(W===Ir){w===!0&&(Ae(s.BLEND),w=!1);return}if(w===!1&&(fe(s.BLEND),w=!0),W!==ty){if(W!==S||bt!==P){if((p!==os||T!==os)&&(s.blendEquation(s.FUNC_ADD),p=os,T=os),bt)switch(W){case co:s.blendFuncSeparate(s.ONE,s.ONE_MINUS_SRC_ALPHA,s.ONE,s.ONE_MINUS_SRC_ALPHA);break;case Wm:s.blendFunc(s.ONE,s.ONE);break;case Xm:s.blendFuncSeparate(s.ZERO,s.ONE_MINUS_SRC_COLOR,s.ZERO,s.ONE);break;case Ym:s.blendFuncSeparate(s.ZERO,s.SRC_COLOR,s.ZERO,s.SRC_ALPHA);break;default:console.error("THREE.WebGLState: Invalid blending: ",W);break}else switch(W){case co:s.blendFuncSeparate(s.SRC_ALPHA,s.ONE_MINUS_SRC_ALPHA,s.ONE,s.ONE_MINUS_SRC_ALPHA);break;case Wm:s.blendFunc(s.SRC_ALPHA,s.ONE);break;case Xm:s.blendFuncSeparate(s.ZERO,s.ONE_MINUS_SRC_COLOR,s.ZERO,s.ONE);break;case Ym:s.blendFunc(s.ZERO,s.SRC_COLOR);break;default:console.error("THREE.WebGLState: Invalid blending: ",W);break}N=null,C=null,B=null,O=null,I.set(0,0,0),U=0,S=W,P=bt}return}Ue=Ue||Pe,Ie=Ie||ae,ct=ct||me,(Pe!==p||Ue!==T)&&(s.blendEquationSeparate(gt[Pe],gt[Ue]),p=Pe,T=Ue),(ae!==N||me!==C||Ie!==B||ct!==O)&&(s.blendFuncSeparate(Lt[ae],Lt[me],Lt[Ie],Lt[ct]),N=ae,C=me,B=Ie,O=ct),(Ht.equals(I)===!1||rn!==U)&&(s.blendColor(Ht.r,Ht.g,Ht.b,rn),I.copy(Ht),U=rn),S=W,P=!1}function qt(W,Pe){W.side===Zn?Ae(s.CULL_FACE):fe(s.CULL_FACE);let ae=W.side===Gn;Pe&&(ae=!ae),pt(ae),W.blending===co&&W.transparent===!1?X(Ir):X(W.blending,W.blendEquation,W.blendSrc,W.blendDst,W.blendEquationAlpha,W.blendSrcAlpha,W.blendDstAlpha,W.blendColor,W.blendAlpha,W.premultipliedAlpha),d.setFunc(W.depthFunc),d.setTest(W.depthTest),d.setMask(W.depthWrite),l.setMask(W.colorWrite);const me=W.stencilWrite;u.setTest(me),me&&(u.setMask(W.stencilWriteMask),u.setFunc(W.stencilFunc,W.stencilRef,W.stencilFuncMask),u.setOp(W.stencilFail,W.stencilZFail,W.stencilZPass)),Dt(W.polygonOffset,W.polygonOffsetFactor,W.polygonOffsetUnits),W.alphaToCoverage===!0?fe(s.SAMPLE_ALPHA_TO_COVERAGE):Ae(s.SAMPLE_ALPHA_TO_COVERAGE)}function pt(W){b!==W&&(W?s.frontFace(s.CW):s.frontFace(s.CCW),b=W)}function ht(W){W!==Q_?(fe(s.CULL_FACE),W!==z&&(W===Gm?s.cullFace(s.BACK):W===ey?s.cullFace(s.FRONT):s.cullFace(s.FRONT_AND_BACK))):Ae(s.CULL_FACE),z=W}function Je(W){W!==ee&&(se&&s.lineWidth(W),ee=W)}function Dt(W,Pe,ae){W?(fe(s.POLYGON_OFFSET_FILL),(q!==Pe||le!==ae)&&(s.polygonOffset(Pe,ae),q=Pe,le=ae)):Ae(s.POLYGON_OFFSET_FILL)}function Ze(W){W?fe(s.SCISSOR_TEST):Ae(s.SCISSOR_TEST)}function D(W){W===void 0&&(W=s.TEXTURE0+he-1),de!==W&&(s.activeTexture(W),de=W)}function R(W,Pe,ae){ae===void 0&&(de===null?ae=s.TEXTURE0+he-1:ae=de);let me=oe[ae];me===void 0&&(me={type:void 0,texture:void 0},oe[ae]=me),(me.type!==W||me.texture!==Pe)&&(de!==ae&&(s.activeTexture(ae),de=ae),s.bindTexture(W,Pe||ge[W]),me.type=W,me.texture=Pe)}function Q(){const W=oe[de];W!==void 0&&W.type!==void 0&&(s.bindTexture(W.type,null),W.type=void 0,W.texture=void 0)}function xe(){try{s.compressedTexImage2D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function _e(){try{s.compressedTexImage3D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function pe(){try{s.texSubImage2D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function Xe(){try{s.texSubImage3D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function Ne(){try{s.compressedTexSubImage2D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function Fe(){try{s.compressedTexSubImage3D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function xt(){try{s.texStorage2D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function Me(){try{s.texStorage3D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function Be(){try{s.texImage2D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function tt(){try{s.texImage3D.apply(s,arguments)}catch(W){console.error("THREE.WebGLState:",W)}}function it(W){Re.equals(W)===!1&&(s.scissor(W.x,W.y,W.z,W.w),Re.copy(W))}function He(W){Z.equals(W)===!1&&(s.viewport(W.x,W.y,W.z,W.w),Z.copy(W))}function yt(W,Pe){let ae=g.get(Pe);ae===void 0&&(ae=new WeakMap,g.set(Pe,ae));let me=ae.get(W);me===void 0&&(me=s.getUniformBlockIndex(Pe,W.name),ae.set(W,me))}function lt(W,Pe){const me=g.get(Pe).get(W);h.get(Pe)!==me&&(s.uniformBlockBinding(Pe,me,W.__bindingPointIndex),h.set(Pe,me))}function Pt(){s.disable(s.BLEND),s.disable(s.CULL_FACE),s.disable(s.DEPTH_TEST),s.disable(s.POLYGON_OFFSET_FILL),s.disable(s.SCISSOR_TEST),s.disable(s.STENCIL_TEST),s.disable(s.SAMPLE_ALPHA_TO_COVERAGE),s.blendEquation(s.FUNC_ADD),s.blendFunc(s.ONE,s.ZERO),s.blendFuncSeparate(s.ONE,s.ZERO,s.ONE,s.ZERO),s.blendColor(0,0,0,0),s.colorMask(!0,!0,!0,!0),s.clearColor(0,0,0,0),s.depthMask(!0),s.depthFunc(s.LESS),d.setReversed(!1),s.clearDepth(1),s.stencilMask(4294967295),s.stencilFunc(s.ALWAYS,0,4294967295),s.stencilOp(s.KEEP,s.KEEP,s.KEEP),s.clearStencil(0),s.cullFace(s.BACK),s.frontFace(s.CCW),s.polygonOffset(0,0),s.activeTexture(s.TEXTURE0),s.bindFramebuffer(s.FRAMEBUFFER,null),s.bindFramebuffer(s.DRAW_FRAMEBUFFER,null),s.bindFramebuffer(s.READ_FRAMEBUFFER,null),s.useProgram(null),s.lineWidth(1),s.scissor(0,0,s.canvas.width,s.canvas.height),s.viewport(0,0,s.canvas.width,s.canvas.height),v={},de=null,oe={},_={},y=new WeakMap,M=[],E=null,w=!1,S=null,p=null,N=null,C=null,T=null,B=null,O=null,I=new _t(0,0,0),U=0,P=!1,b=null,z=null,ee=null,q=null,le=null,Re.set(0,0,s.canvas.width,s.canvas.height),Z.set(0,0,s.canvas.width,s.canvas.height),l.reset(),d.reset(),u.reset()}return{buffers:{color:l,depth:d,stencil:u},enable:fe,disable:Ae,bindFramebuffer:be,drawBuffers:We,useProgram:wt,setBlending:X,setMaterial:qt,setFlipSided:pt,setCullFace:ht,setLineWidth:Je,setPolygonOffset:Dt,setScissorTest:Ze,activeTexture:D,bindTexture:R,unbindTexture:Q,compressedTexImage2D:xe,compressedTexImage3D:_e,texImage2D:Be,texImage3D:tt,updateUBOMapping:yt,uniformBlockBinding:lt,texStorage2D:xt,texStorage3D:Me,texSubImage2D:pe,texSubImage3D:Xe,compressedTexSubImage2D:Ne,compressedTexSubImage3D:Fe,scissor:it,viewport:He,reset:Pt}}function B0(s,e,t,r){const o=Bw(r);switch(t){case Rg:return s*e;case Pg:return s*e;case Lg:return s*e*2;case Dg:return s*e/o.components*o.byteLength;case Zh:return s*e/o.components*o.byteLength;case Ig:return s*e*2/o.components*o.byteLength;case Jh:return s*e*2/o.components*o.byteLength;case Ng:return s*e*3/o.components*o.byteLength;case Mi:return s*e*4/o.components*o.byteLength;case Qh:return s*e*4/o.components*o.byteLength;case ac:case lc:return Math.floor((s+3)/4)*Math.floor((e+3)/4)*8;case cc:case uc:return Math.floor((s+3)/4)*Math.floor((e+3)/4)*16;case uh:case hh:return Math.max(s,16)*Math.max(e,8)/4;case ch:case dh:return Math.max(s,8)*Math.max(e,8)/2;case fh:case ph:return Math.floor((s+3)/4)*Math.floor((e+3)/4)*8;case mh:return Math.floor((s+3)/4)*Math.floor((e+3)/4)*16;case gh:return Math.floor((s+3)/4)*Math.floor((e+3)/4)*16;case xh:return Math.floor((s+4)/5)*Math.floor((e+3)/4)*16;case vh:return Math.floor((s+4)/5)*Math.floor((e+4)/5)*16;case _h:return Math.floor((s+5)/6)*Math.floor((e+4)/5)*16;case yh:return Math.floor((s+5)/6)*Math.floor((e+5)/6)*16;case Sh:return Math.floor((s+7)/8)*Math.floor((e+4)/5)*16;case Mh:return Math.floor((s+7)/8)*Math.floor((e+5)/6)*16;case Eh:return Math.floor((s+7)/8)*Math.floor((e+7)/8)*16;case wh:return Math.floor((s+9)/10)*Math.floor((e+4)/5)*16;case bh:return Math.floor((s+9)/10)*Math.floor((e+5)/6)*16;case Th:return Math.floor((s+9)/10)*Math.floor((e+7)/8)*16;case Ah:return Math.floor((s+9)/10)*Math.floor((e+9)/10)*16;case Ch:return Math.floor((s+11)/12)*Math.floor((e+9)/10)*16;case Rh:return Math.floor((s+11)/12)*Math.floor((e+11)/12)*16;case dc:case Nh:case Ph:return Math.ceil(s/4)*Math.ceil(e/4)*16;case Ug:case Lh:return Math.ceil(s/4)*Math.ceil(e/4)*8;case Dh:case Ih:return Math.ceil(s/4)*Math.ceil(e/4)*16}throw new Error(`Unable to determine texture byte length for ${t} format.`)}function Bw(s){switch(s){case rr:case Tg:return{byteLength:1,components:1};case xa:case Ag:case Ea:return{byteLength:2,components:1};case qh:case Kh:return{byteLength:2,components:4};case us:case $h:case er:return{byteLength:4,components:1};case Cg:return{byteLength:4,components:3}}throw new Error(`Unknown texture type ${s}.`)}function Hw(s,e,t,r,o,l,d){const u=e.has("WEBGL_multisampled_render_to_texture")?e.get("WEBGL_multisampled_render_to_texture"):null,h=typeof navigator>"u"?!1:/OculusBrowser/g.test(navigator.userAgent),g=new Ce,v=new WeakMap;let _;const y=new WeakMap;let M=!1;try{M=typeof OffscreenCanvas<"u"&&new OffscreenCanvas(1,1).getContext("2d")!==null}catch{}function E(D,R){return M?new OffscreenCanvas(D,R):vc("canvas")}function w(D,R,Q){let xe=1;const _e=Ze(D);if((_e.width>Q||_e.height>Q)&&(xe=Q/Math.max(_e.width,_e.height)),xe<1)if(typeof HTMLImageElement<"u"&&D instanceof HTMLImageElement||typeof HTMLCanvasElement<"u"&&D instanceof HTMLCanvasElement||typeof ImageBitmap<"u"&&D instanceof ImageBitmap||typeof VideoFrame<"u"&&D instanceof VideoFrame){const pe=Math.floor(xe*_e.width),Xe=Math.floor(xe*_e.height);_===void 0&&(_=E(pe,Xe));const Ne=R?E(pe,Xe):_;return Ne.width=pe,Ne.height=Xe,Ne.getContext("2d").drawImage(D,0,0,pe,Xe),console.warn("THREE.WebGLRenderer: Texture has been resized from ("+_e.width+"x"+_e.height+") to ("+pe+"x"+Xe+")."),Ne}else return"data"in D&&console.warn("THREE.WebGLRenderer: Image in DataTexture is too big ("+_e.width+"x"+_e.height+")."),D;return D}function S(D){return D.generateMipmaps}function p(D){s.generateMipmap(D)}function N(D){return D.isWebGLCubeRenderTarget?s.TEXTURE_CUBE_MAP:D.isWebGL3DRenderTarget?s.TEXTURE_3D:D.isWebGLArrayRenderTarget||D.isCompressedArrayTexture?s.TEXTURE_2D_ARRAY:s.TEXTURE_2D}function C(D,R,Q,xe,_e=!1){if(D!==null){if(s[D]!==void 0)return s[D];console.warn("THREE.WebGLRenderer: Attempt to use non-existing WebGL internal format '"+D+"'")}let pe=R;if(R===s.RED&&(Q===s.FLOAT&&(pe=s.R32F),Q===s.HALF_FLOAT&&(pe=s.R16F),Q===s.UNSIGNED_BYTE&&(pe=s.R8)),R===s.RED_INTEGER&&(Q===s.UNSIGNED_BYTE&&(pe=s.R8UI),Q===s.UNSIGNED_SHORT&&(pe=s.R16UI),Q===s.UNSIGNED_INT&&(pe=s.R32UI),Q===s.BYTE&&(pe=s.R8I),Q===s.SHORT&&(pe=s.R16I),Q===s.INT&&(pe=s.R32I)),R===s.RG&&(Q===s.FLOAT&&(pe=s.RG32F),Q===s.HALF_FLOAT&&(pe=s.RG16F),Q===s.UNSIGNED_BYTE&&(pe=s.RG8)),R===s.RG_INTEGER&&(Q===s.UNSIGNED_BYTE&&(pe=s.RG8UI),Q===s.UNSIGNED_SHORT&&(pe=s.RG16UI),Q===s.UNSIGNED_INT&&(pe=s.RG32UI),Q===s.BYTE&&(pe=s.RG8I),Q===s.SHORT&&(pe=s.RG16I),Q===s.INT&&(pe=s.RG32I)),R===s.RGB_INTEGER&&(Q===s.UNSIGNED_BYTE&&(pe=s.RGB8UI),Q===s.UNSIGNED_SHORT&&(pe=s.RGB16UI),Q===s.UNSIGNED_INT&&(pe=s.RGB32UI),Q===s.BYTE&&(pe=s.RGB8I),Q===s.SHORT&&(pe=s.RGB16I),Q===s.INT&&(pe=s.RGB32I)),R===s.RGBA_INTEGER&&(Q===s.UNSIGNED_BYTE&&(pe=s.RGBA8UI),Q===s.UNSIGNED_SHORT&&(pe=s.RGBA16UI),Q===s.UNSIGNED_INT&&(pe=s.RGBA32UI),Q===s.BYTE&&(pe=s.RGBA8I),Q===s.SHORT&&(pe=s.RGBA16I),Q===s.INT&&(pe=s.RGBA32I)),R===s.RGB&&Q===s.UNSIGNED_INT_5_9_9_9_REV&&(pe=s.RGB9_E5),R===s.RGBA){const Xe=_e?bc:At.getTransfer(xe);Q===s.FLOAT&&(pe=s.RGBA32F),Q===s.HALF_FLOAT&&(pe=s.RGBA16F),Q===s.UNSIGNED_BYTE&&(pe=Xe===Ut?s.SRGB8_ALPHA8:s.RGBA8),Q===s.UNSIGNED_SHORT_4_4_4_4&&(pe=s.RGBA4),Q===s.UNSIGNED_SHORT_5_5_5_1&&(pe=s.RGB5_A1)}return(pe===s.R16F||pe===s.R32F||pe===s.RG16F||pe===s.RG32F||pe===s.RGBA16F||pe===s.RGBA32F)&&e.get("EXT_color_buffer_float"),pe}function T(D,R){let Q;return D?R===null||R===us||R===go?Q=s.DEPTH24_STENCIL8:R===er?Q=s.DEPTH32F_STENCIL8:R===xa&&(Q=s.DEPTH24_STENCIL8,console.warn("DepthTexture: 16 bit depth attachment is not supported with stencil. Using 24-bit attachment.")):R===null||R===us||R===go?Q=s.DEPTH_COMPONENT24:R===er?Q=s.DEPTH_COMPONENT32F:R===xa&&(Q=s.DEPTH_COMPONENT16),Q}function B(D,R){return S(D)===!0||D.isFramebufferTexture&&D.minFilter!==Ei&&D.minFilter!==Di?Math.log2(Math.max(R.width,R.height))+1:D.mipmaps!==void 0&&D.mipmaps.length>0?D.mipmaps.length:D.isCompressedTexture&&Array.isArray(D.image)?R.mipmaps.length:1}function O(D){const R=D.target;R.removeEventListener("dispose",O),U(R),R.isVideoTexture&&v.delete(R)}function I(D){const R=D.target;R.removeEventListener("dispose",I),b(R)}function U(D){const R=r.get(D);if(R.__webglInit===void 0)return;const Q=D.source,xe=y.get(Q);if(xe){const _e=xe[R.__cacheKey];_e.usedTimes--,_e.usedTimes===0&&P(D),Object.keys(xe).length===0&&y.delete(Q)}r.remove(D)}function P(D){const R=r.get(D);s.deleteTexture(R.__webglTexture);const Q=D.source,xe=y.get(Q);delete xe[R.__cacheKey],d.memory.textures--}function b(D){const R=r.get(D);if(D.depthTexture&&(D.depthTexture.dispose(),r.remove(D.depthTexture)),D.isWebGLCubeRenderTarget)for(let xe=0;xe<6;xe++){if(Array.isArray(R.__webglFramebuffer[xe]))for(let _e=0;_e<R.__webglFramebuffer[xe].length;_e++)s.deleteFramebuffer(R.__webglFramebuffer[xe][_e]);else s.deleteFramebuffer(R.__webglFramebuffer[xe]);R.__webglDepthbuffer&&s.deleteRenderbuffer(R.__webglDepthbuffer[xe])}else{if(Array.isArray(R.__webglFramebuffer))for(let xe=0;xe<R.__webglFramebuffer.length;xe++)s.deleteFramebuffer(R.__webglFramebuffer[xe]);else s.deleteFramebuffer(R.__webglFramebuffer);if(R.__webglDepthbuffer&&s.deleteRenderbuffer(R.__webglDepthbuffer),R.__webglMultisampledFramebuffer&&s.deleteFramebuffer(R.__webglMultisampledFramebuffer),R.__webglColorRenderbuffer)for(let xe=0;xe<R.__webglColorRenderbuffer.length;xe++)R.__webglColorRenderbuffer[xe]&&s.deleteRenderbuffer(R.__webglColorRenderbuffer[xe]);R.__webglDepthRenderbuffer&&s.deleteRenderbuffer(R.__webglDepthRenderbuffer)}const Q=D.textures;for(let xe=0,_e=Q.length;xe<_e;xe++){const pe=r.get(Q[xe]);pe.__webglTexture&&(s.deleteTexture(pe.__webglTexture),d.memory.textures--),r.remove(Q[xe])}r.remove(D)}let z=0;function ee(){z=0}function q(){const D=z;return D>=o.maxTextures&&console.warn("THREE.WebGLTextures: Trying to use "+D+" texture units while this GPU supports only "+o.maxTextures),z+=1,D}function le(D){const R=[];return R.push(D.wrapS),R.push(D.wrapT),R.push(D.wrapR||0),R.push(D.magFilter),R.push(D.minFilter),R.push(D.anisotropy),R.push(D.internalFormat),R.push(D.format),R.push(D.type),R.push(D.generateMipmaps),R.push(D.premultiplyAlpha),R.push(D.flipY),R.push(D.unpackAlignment),R.push(D.colorSpace),R.join()}function he(D,R){const Q=r.get(D);if(D.isVideoTexture&&Je(D),D.isRenderTargetTexture===!1&&D.version>0&&Q.__version!==D.version){const xe=D.image;if(xe===null)console.warn("THREE.WebGLRenderer: Texture marked for update but no image data found.");else if(xe.complete===!1)console.warn("THREE.WebGLRenderer: Texture marked for update but image is incomplete");else{Z(Q,D,R);return}}t.bindTexture(s.TEXTURE_2D,Q.__webglTexture,s.TEXTURE0+R)}function se(D,R){const Q=r.get(D);if(D.version>0&&Q.__version!==D.version){Z(Q,D,R);return}t.bindTexture(s.TEXTURE_2D_ARRAY,Q.__webglTexture,s.TEXTURE0+R)}function ue(D,R){const Q=r.get(D);if(D.version>0&&Q.__version!==D.version){Z(Q,D,R);return}t.bindTexture(s.TEXTURE_3D,Q.__webglTexture,s.TEXTURE0+R)}function j(D,R){const Q=r.get(D);if(D.version>0&&Q.__version!==D.version){ce(Q,D,R);return}t.bindTexture(s.TEXTURE_CUBE_MAP,Q.__webglTexture,s.TEXTURE0+R)}const de={[ah]:s.REPEAT,[ls]:s.CLAMP_TO_EDGE,[lh]:s.MIRRORED_REPEAT},oe={[Ei]:s.NEAREST,[Ay]:s.NEAREST_MIPMAP_NEAREST,[Pl]:s.NEAREST_MIPMAP_LINEAR,[Di]:s.LINEAR,[fd]:s.LINEAR_MIPMAP_NEAREST,[cs]:s.LINEAR_MIPMAP_LINEAR},F={[Py]:s.NEVER,[ky]:s.ALWAYS,[Ly]:s.LESS,[kg]:s.LEQUAL,[Dy]:s.EQUAL,[Oy]:s.GEQUAL,[Iy]:s.GREATER,[Uy]:s.NOTEQUAL};function re(D,R){if(R.type===er&&e.has("OES_texture_float_linear")===!1&&(R.magFilter===Di||R.magFilter===fd||R.magFilter===Pl||R.magFilter===cs||R.minFilter===Di||R.minFilter===fd||R.minFilter===Pl||R.minFilter===cs)&&console.warn("THREE.WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device."),s.texParameteri(D,s.TEXTURE_WRAP_S,de[R.wrapS]),s.texParameteri(D,s.TEXTURE_WRAP_T,de[R.wrapT]),(D===s.TEXTURE_3D||D===s.TEXTURE_2D_ARRAY)&&s.texParameteri(D,s.TEXTURE_WRAP_R,de[R.wrapR]),s.texParameteri(D,s.TEXTURE_MAG_FILTER,oe[R.magFilter]),s.texParameteri(D,s.TEXTURE_MIN_FILTER,oe[R.minFilter]),R.compareFunction&&(s.texParameteri(D,s.TEXTURE_COMPARE_MODE,s.COMPARE_REF_TO_TEXTURE),s.texParameteri(D,s.TEXTURE_COMPARE_FUNC,F[R.compareFunction])),e.has("EXT_texture_filter_anisotropic")===!0){if(R.magFilter===Ei||R.minFilter!==Pl&&R.minFilter!==cs||R.type===er&&e.has("OES_texture_float_linear")===!1)return;if(R.anisotropy>1||r.get(R).__currentAnisotropy){const Q=e.get("EXT_texture_filter_anisotropic");s.texParameterf(D,Q.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(R.anisotropy,o.getMaxAnisotropy())),r.get(R).__currentAnisotropy=R.anisotropy}}}function Re(D,R){let Q=!1;D.__webglInit===void 0&&(D.__webglInit=!0,R.addEventListener("dispose",O));const xe=R.source;let _e=y.get(xe);_e===void 0&&(_e={},y.set(xe,_e));const pe=le(R);if(pe!==D.__cacheKey){_e[pe]===void 0&&(_e[pe]={texture:s.createTexture(),usedTimes:0},d.memory.textures++,Q=!0),_e[pe].usedTimes++;const Xe=_e[D.__cacheKey];Xe!==void 0&&(_e[D.__cacheKey].usedTimes--,Xe.usedTimes===0&&P(R)),D.__cacheKey=pe,D.__webglTexture=_e[pe].texture}return Q}function Z(D,R,Q){let xe=s.TEXTURE_2D;(R.isDataArrayTexture||R.isCompressedArrayTexture)&&(xe=s.TEXTURE_2D_ARRAY),R.isData3DTexture&&(xe=s.TEXTURE_3D);const _e=Re(D,R),pe=R.source;t.bindTexture(xe,D.__webglTexture,s.TEXTURE0+Q);const Xe=r.get(pe);if(pe.version!==Xe.__version||_e===!0){t.activeTexture(s.TEXTURE0+Q);const Ne=At.getPrimaries(At.workingColorSpace),Fe=R.colorSpace===Dr?null:At.getPrimaries(R.colorSpace),xt=R.colorSpace===Dr||Ne===Fe?s.NONE:s.BROWSER_DEFAULT_WEBGL;s.pixelStorei(s.UNPACK_FLIP_Y_WEBGL,R.flipY),s.pixelStorei(s.UNPACK_PREMULTIPLY_ALPHA_WEBGL,R.premultiplyAlpha),s.pixelStorei(s.UNPACK_ALIGNMENT,R.unpackAlignment),s.pixelStorei(s.UNPACK_COLORSPACE_CONVERSION_WEBGL,xt);let Me=w(R.image,!1,o.maxTextureSize);Me=Dt(R,Me);const Be=l.convert(R.format,R.colorSpace),tt=l.convert(R.type);let it=C(R.internalFormat,Be,tt,R.colorSpace,R.isVideoTexture);re(xe,R);let He;const yt=R.mipmaps,lt=R.isVideoTexture!==!0,Pt=Xe.__version===void 0||_e===!0,W=pe.dataReady,Pe=B(R,Me);if(R.isDepthTexture)it=T(R.format===xo,R.type),Pt&&(lt?t.texStorage2D(s.TEXTURE_2D,1,it,Me.width,Me.height):t.texImage2D(s.TEXTURE_2D,0,it,Me.width,Me.height,0,Be,tt,null));else if(R.isDataTexture)if(yt.length>0){lt&&Pt&&t.texStorage2D(s.TEXTURE_2D,Pe,it,yt[0].width,yt[0].height);for(let ae=0,me=yt.length;ae<me;ae++)He=yt[ae],lt?W&&t.texSubImage2D(s.TEXTURE_2D,ae,0,0,He.width,He.height,Be,tt,He.data):t.texImage2D(s.TEXTURE_2D,ae,it,He.width,He.height,0,Be,tt,He.data);R.generateMipmaps=!1}else lt?(Pt&&t.texStorage2D(s.TEXTURE_2D,Pe,it,Me.width,Me.height),W&&t.texSubImage2D(s.TEXTURE_2D,0,0,0,Me.width,Me.height,Be,tt,Me.data)):t.texImage2D(s.TEXTURE_2D,0,it,Me.width,Me.height,0,Be,tt,Me.data);else if(R.isCompressedTexture)if(R.isCompressedArrayTexture){lt&&Pt&&t.texStorage3D(s.TEXTURE_2D_ARRAY,Pe,it,yt[0].width,yt[0].height,Me.depth);for(let ae=0,me=yt.length;ae<me;ae++)if(He=yt[ae],R.format!==Mi)if(Be!==null)if(lt){if(W)if(R.layerUpdates.size>0){const Ue=B0(He.width,He.height,R.format,R.type);for(const Ie of R.layerUpdates){const ct=He.data.subarray(Ie*Ue/He.data.BYTES_PER_ELEMENT,(Ie+1)*Ue/He.data.BYTES_PER_ELEMENT);t.compressedTexSubImage3D(s.TEXTURE_2D_ARRAY,ae,0,0,Ie,He.width,He.height,1,Be,ct)}R.clearLayerUpdates()}else t.compressedTexSubImage3D(s.TEXTURE_2D_ARRAY,ae,0,0,0,He.width,He.height,Me.depth,Be,He.data)}else t.compressedTexImage3D(s.TEXTURE_2D_ARRAY,ae,it,He.width,He.height,Me.depth,0,He.data,0,0);else console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()");else lt?W&&t.texSubImage3D(s.TEXTURE_2D_ARRAY,ae,0,0,0,He.width,He.height,Me.depth,Be,tt,He.data):t.texImage3D(s.TEXTURE_2D_ARRAY,ae,it,He.width,He.height,Me.depth,0,Be,tt,He.data)}else{lt&&Pt&&t.texStorage2D(s.TEXTURE_2D,Pe,it,yt[0].width,yt[0].height);for(let ae=0,me=yt.length;ae<me;ae++)He=yt[ae],R.format!==Mi?Be!==null?lt?W&&t.compressedTexSubImage2D(s.TEXTURE_2D,ae,0,0,He.width,He.height,Be,He.data):t.compressedTexImage2D(s.TEXTURE_2D,ae,it,He.width,He.height,0,He.data):console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()"):lt?W&&t.texSubImage2D(s.TEXTURE_2D,ae,0,0,He.width,He.height,Be,tt,He.data):t.texImage2D(s.TEXTURE_2D,ae,it,He.width,He.height,0,Be,tt,He.data)}else if(R.isDataArrayTexture)if(lt){if(Pt&&t.texStorage3D(s.TEXTURE_2D_ARRAY,Pe,it,Me.width,Me.height,Me.depth),W)if(R.layerUpdates.size>0){const ae=B0(Me.width,Me.height,R.format,R.type);for(const me of R.layerUpdates){const Ue=Me.data.subarray(me*ae/Me.data.BYTES_PER_ELEMENT,(me+1)*ae/Me.data.BYTES_PER_ELEMENT);t.texSubImage3D(s.TEXTURE_2D_ARRAY,0,0,0,me,Me.width,Me.height,1,Be,tt,Ue)}R.clearLayerUpdates()}else t.texSubImage3D(s.TEXTURE_2D_ARRAY,0,0,0,0,Me.width,Me.height,Me.depth,Be,tt,Me.data)}else t.texImage3D(s.TEXTURE_2D_ARRAY,0,it,Me.width,Me.height,Me.depth,0,Be,tt,Me.data);else if(R.isData3DTexture)lt?(Pt&&t.texStorage3D(s.TEXTURE_3D,Pe,it,Me.width,Me.height,Me.depth),W&&t.texSubImage3D(s.TEXTURE_3D,0,0,0,0,Me.width,Me.height,Me.depth,Be,tt,Me.data)):t.texImage3D(s.TEXTURE_3D,0,it,Me.width,Me.height,Me.depth,0,Be,tt,Me.data);else if(R.isFramebufferTexture){if(Pt)if(lt)t.texStorage2D(s.TEXTURE_2D,Pe,it,Me.width,Me.height);else{let ae=Me.width,me=Me.height;for(let Ue=0;Ue<Pe;Ue++)t.texImage2D(s.TEXTURE_2D,Ue,it,ae,me,0,Be,tt,null),ae>>=1,me>>=1}}else if(yt.length>0){if(lt&&Pt){const ae=Ze(yt[0]);t.texStorage2D(s.TEXTURE_2D,Pe,it,ae.width,ae.height)}for(let ae=0,me=yt.length;ae<me;ae++)He=yt[ae],lt?W&&t.texSubImage2D(s.TEXTURE_2D,ae,0,0,Be,tt,He):t.texImage2D(s.TEXTURE_2D,ae,it,Be,tt,He);R.generateMipmaps=!1}else if(lt){if(Pt){const ae=Ze(Me);t.texStorage2D(s.TEXTURE_2D,Pe,it,ae.width,ae.height)}W&&t.texSubImage2D(s.TEXTURE_2D,0,0,0,Be,tt,Me)}else t.texImage2D(s.TEXTURE_2D,0,it,Be,tt,Me);S(R)&&p(xe),Xe.__version=pe.version,R.onUpdate&&R.onUpdate(R)}D.__version=R.version}function ce(D,R,Q){if(R.image.length!==6)return;const xe=Re(D,R),_e=R.source;t.bindTexture(s.TEXTURE_CUBE_MAP,D.__webglTexture,s.TEXTURE0+Q);const pe=r.get(_e);if(_e.version!==pe.__version||xe===!0){t.activeTexture(s.TEXTURE0+Q);const Xe=At.getPrimaries(At.workingColorSpace),Ne=R.colorSpace===Dr?null:At.getPrimaries(R.colorSpace),Fe=R.colorSpace===Dr||Xe===Ne?s.NONE:s.BROWSER_DEFAULT_WEBGL;s.pixelStorei(s.UNPACK_FLIP_Y_WEBGL,R.flipY),s.pixelStorei(s.UNPACK_PREMULTIPLY_ALPHA_WEBGL,R.premultiplyAlpha),s.pixelStorei(s.UNPACK_ALIGNMENT,R.unpackAlignment),s.pixelStorei(s.UNPACK_COLORSPACE_CONVERSION_WEBGL,Fe);const xt=R.isCompressedTexture||R.image[0].isCompressedTexture,Me=R.image[0]&&R.image[0].isDataTexture,Be=[];for(let me=0;me<6;me++)!xt&&!Me?Be[me]=w(R.image[me],!0,o.maxCubemapSize):Be[me]=Me?R.image[me].image:R.image[me],Be[me]=Dt(R,Be[me]);const tt=Be[0],it=l.convert(R.format,R.colorSpace),He=l.convert(R.type),yt=C(R.internalFormat,it,He,R.colorSpace),lt=R.isVideoTexture!==!0,Pt=pe.__version===void 0||xe===!0,W=_e.dataReady;let Pe=B(R,tt);re(s.TEXTURE_CUBE_MAP,R);let ae;if(xt){lt&&Pt&&t.texStorage2D(s.TEXTURE_CUBE_MAP,Pe,yt,tt.width,tt.height);for(let me=0;me<6;me++){ae=Be[me].mipmaps;for(let Ue=0;Ue<ae.length;Ue++){const Ie=ae[Ue];R.format!==Mi?it!==null?lt?W&&t.compressedTexSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue,0,0,Ie.width,Ie.height,it,Ie.data):t.compressedTexImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue,yt,Ie.width,Ie.height,0,Ie.data):console.warn("THREE.WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()"):lt?W&&t.texSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue,0,0,Ie.width,Ie.height,it,He,Ie.data):t.texImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue,yt,Ie.width,Ie.height,0,it,He,Ie.data)}}}else{if(ae=R.mipmaps,lt&&Pt){ae.length>0&&Pe++;const me=Ze(Be[0]);t.texStorage2D(s.TEXTURE_CUBE_MAP,Pe,yt,me.width,me.height)}for(let me=0;me<6;me++)if(Me){lt?W&&t.texSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,0,0,0,Be[me].width,Be[me].height,it,He,Be[me].data):t.texImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,0,yt,Be[me].width,Be[me].height,0,it,He,Be[me].data);for(let Ue=0;Ue<ae.length;Ue++){const ct=ae[Ue].image[me].image;lt?W&&t.texSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue+1,0,0,ct.width,ct.height,it,He,ct.data):t.texImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue+1,yt,ct.width,ct.height,0,it,He,ct.data)}}else{lt?W&&t.texSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,0,0,0,it,He,Be[me]):t.texImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,0,yt,it,He,Be[me]);for(let Ue=0;Ue<ae.length;Ue++){const Ie=ae[Ue];lt?W&&t.texSubImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue+1,0,0,it,He,Ie.image[me]):t.texImage2D(s.TEXTURE_CUBE_MAP_POSITIVE_X+me,Ue+1,yt,it,He,Ie.image[me])}}}S(R)&&p(s.TEXTURE_CUBE_MAP),pe.__version=_e.version,R.onUpdate&&R.onUpdate(R)}D.__version=R.version}function ge(D,R,Q,xe,_e,pe){const Xe=l.convert(Q.format,Q.colorSpace),Ne=l.convert(Q.type),Fe=C(Q.internalFormat,Xe,Ne,Q.colorSpace),xt=r.get(R),Me=r.get(Q);if(Me.__renderTarget=R,!xt.__hasExternalTextures){const Be=Math.max(1,R.width>>pe),tt=Math.max(1,R.height>>pe);_e===s.TEXTURE_3D||_e===s.TEXTURE_2D_ARRAY?t.texImage3D(_e,pe,Fe,Be,tt,R.depth,0,Xe,Ne,null):t.texImage2D(_e,pe,Fe,Be,tt,0,Xe,Ne,null)}t.bindFramebuffer(s.FRAMEBUFFER,D),ht(R)?u.framebufferTexture2DMultisampleEXT(s.FRAMEBUFFER,xe,_e,Me.__webglTexture,0,pt(R)):(_e===s.TEXTURE_2D||_e>=s.TEXTURE_CUBE_MAP_POSITIVE_X&&_e<=s.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&s.framebufferTexture2D(s.FRAMEBUFFER,xe,_e,Me.__webglTexture,pe),t.bindFramebuffer(s.FRAMEBUFFER,null)}function fe(D,R,Q){if(s.bindRenderbuffer(s.RENDERBUFFER,D),R.depthBuffer){const xe=R.depthTexture,_e=xe&&xe.isDepthTexture?xe.type:null,pe=T(R.stencilBuffer,_e),Xe=R.stencilBuffer?s.DEPTH_STENCIL_ATTACHMENT:s.DEPTH_ATTACHMENT,Ne=pt(R);ht(R)?u.renderbufferStorageMultisampleEXT(s.RENDERBUFFER,Ne,pe,R.width,R.height):Q?s.renderbufferStorageMultisample(s.RENDERBUFFER,Ne,pe,R.width,R.height):s.renderbufferStorage(s.RENDERBUFFER,pe,R.width,R.height),s.framebufferRenderbuffer(s.FRAMEBUFFER,Xe,s.RENDERBUFFER,D)}else{const xe=R.textures;for(let _e=0;_e<xe.length;_e++){const pe=xe[_e],Xe=l.convert(pe.format,pe.colorSpace),Ne=l.convert(pe.type),Fe=C(pe.internalFormat,Xe,Ne,pe.colorSpace),xt=pt(R);Q&&ht(R)===!1?s.renderbufferStorageMultisample(s.RENDERBUFFER,xt,Fe,R.width,R.height):ht(R)?u.renderbufferStorageMultisampleEXT(s.RENDERBUFFER,xt,Fe,R.width,R.height):s.renderbufferStorage(s.RENDERBUFFER,Fe,R.width,R.height)}}s.bindRenderbuffer(s.RENDERBUFFER,null)}function Ae(D,R){if(R&&R.isWebGLCubeRenderTarget)throw new Error("Depth Texture with cube render targets is not supported");if(t.bindFramebuffer(s.FRAMEBUFFER,D),!(R.depthTexture&&R.depthTexture.isDepthTexture))throw new Error("renderTarget.depthTexture must be an instance of THREE.DepthTexture");const xe=r.get(R.depthTexture);xe.__renderTarget=R,(!xe.__webglTexture||R.depthTexture.image.width!==R.width||R.depthTexture.image.height!==R.height)&&(R.depthTexture.image.width=R.width,R.depthTexture.image.height=R.height,R.depthTexture.needsUpdate=!0),he(R.depthTexture,0);const _e=xe.__webglTexture,pe=pt(R);if(R.depthTexture.format===uo)ht(R)?u.framebufferTexture2DMultisampleEXT(s.FRAMEBUFFER,s.DEPTH_ATTACHMENT,s.TEXTURE_2D,_e,0,pe):s.framebufferTexture2D(s.FRAMEBUFFER,s.DEPTH_ATTACHMENT,s.TEXTURE_2D,_e,0);else if(R.depthTexture.format===xo)ht(R)?u.framebufferTexture2DMultisampleEXT(s.FRAMEBUFFER,s.DEPTH_STENCIL_ATTACHMENT,s.TEXTURE_2D,_e,0,pe):s.framebufferTexture2D(s.FRAMEBUFFER,s.DEPTH_STENCIL_ATTACHMENT,s.TEXTURE_2D,_e,0);else throw new Error("Unknown depthTexture format")}function be(D){const R=r.get(D),Q=D.isWebGLCubeRenderTarget===!0;if(R.__boundDepthTexture!==D.depthTexture){const xe=D.depthTexture;if(R.__depthDisposeCallback&&R.__depthDisposeCallback(),xe){const _e=()=>{delete R.__boundDepthTexture,delete R.__depthDisposeCallback,xe.removeEventListener("dispose",_e)};xe.addEventListener("dispose",_e),R.__depthDisposeCallback=_e}R.__boundDepthTexture=xe}if(D.depthTexture&&!R.__autoAllocateDepthBuffer){if(Q)throw new Error("target.depthTexture not supported in Cube render targets");Ae(R.__webglFramebuffer,D)}else if(Q){R.__webglDepthbuffer=[];for(let xe=0;xe<6;xe++)if(t.bindFramebuffer(s.FRAMEBUFFER,R.__webglFramebuffer[xe]),R.__webglDepthbuffer[xe]===void 0)R.__webglDepthbuffer[xe]=s.createRenderbuffer(),fe(R.__webglDepthbuffer[xe],D,!1);else{const _e=D.stencilBuffer?s.DEPTH_STENCIL_ATTACHMENT:s.DEPTH_ATTACHMENT,pe=R.__webglDepthbuffer[xe];s.bindRenderbuffer(s.RENDERBUFFER,pe),s.framebufferRenderbuffer(s.FRAMEBUFFER,_e,s.RENDERBUFFER,pe)}}else if(t.bindFramebuffer(s.FRAMEBUFFER,R.__webglFramebuffer),R.__webglDepthbuffer===void 0)R.__webglDepthbuffer=s.createRenderbuffer(),fe(R.__webglDepthbuffer,D,!1);else{const xe=D.stencilBuffer?s.DEPTH_STENCIL_ATTACHMENT:s.DEPTH_ATTACHMENT,_e=R.__webglDepthbuffer;s.bindRenderbuffer(s.RENDERBUFFER,_e),s.framebufferRenderbuffer(s.FRAMEBUFFER,xe,s.RENDERBUFFER,_e)}t.bindFramebuffer(s.FRAMEBUFFER,null)}function We(D,R,Q){const xe=r.get(D);R!==void 0&&ge(xe.__webglFramebuffer,D,D.texture,s.COLOR_ATTACHMENT0,s.TEXTURE_2D,0),Q!==void 0&&be(D)}function wt(D){const R=D.texture,Q=r.get(D),xe=r.get(R);D.addEventListener("dispose",I);const _e=D.textures,pe=D.isWebGLCubeRenderTarget===!0,Xe=_e.length>1;if(Xe||(xe.__webglTexture===void 0&&(xe.__webglTexture=s.createTexture()),xe.__version=R.version,d.memory.textures++),pe){Q.__webglFramebuffer=[];for(let Ne=0;Ne<6;Ne++)if(R.mipmaps&&R.mipmaps.length>0){Q.__webglFramebuffer[Ne]=[];for(let Fe=0;Fe<R.mipmaps.length;Fe++)Q.__webglFramebuffer[Ne][Fe]=s.createFramebuffer()}else Q.__webglFramebuffer[Ne]=s.createFramebuffer()}else{if(R.mipmaps&&R.mipmaps.length>0){Q.__webglFramebuffer=[];for(let Ne=0;Ne<R.mipmaps.length;Ne++)Q.__webglFramebuffer[Ne]=s.createFramebuffer()}else Q.__webglFramebuffer=s.createFramebuffer();if(Xe)for(let Ne=0,Fe=_e.length;Ne<Fe;Ne++){const xt=r.get(_e[Ne]);xt.__webglTexture===void 0&&(xt.__webglTexture=s.createTexture(),d.memory.textures++)}if(D.samples>0&&ht(D)===!1){Q.__webglMultisampledFramebuffer=s.createFramebuffer(),Q.__webglColorRenderbuffer=[],t.bindFramebuffer(s.FRAMEBUFFER,Q.__webglMultisampledFramebuffer);for(let Ne=0;Ne<_e.length;Ne++){const Fe=_e[Ne];Q.__webglColorRenderbuffer[Ne]=s.createRenderbuffer(),s.bindRenderbuffer(s.RENDERBUFFER,Q.__webglColorRenderbuffer[Ne]);const xt=l.convert(Fe.format,Fe.colorSpace),Me=l.convert(Fe.type),Be=C(Fe.internalFormat,xt,Me,Fe.colorSpace,D.isXRRenderTarget===!0),tt=pt(D);s.renderbufferStorageMultisample(s.RENDERBUFFER,tt,Be,D.width,D.height),s.framebufferRenderbuffer(s.FRAMEBUFFER,s.COLOR_ATTACHMENT0+Ne,s.RENDERBUFFER,Q.__webglColorRenderbuffer[Ne])}s.bindRenderbuffer(s.RENDERBUFFER,null),D.depthBuffer&&(Q.__webglDepthRenderbuffer=s.createRenderbuffer(),fe(Q.__webglDepthRenderbuffer,D,!0)),t.bindFramebuffer(s.FRAMEBUFFER,null)}}if(pe){t.bindTexture(s.TEXTURE_CUBE_MAP,xe.__webglTexture),re(s.TEXTURE_CUBE_MAP,R);for(let Ne=0;Ne<6;Ne++)if(R.mipmaps&&R.mipmaps.length>0)for(let Fe=0;Fe<R.mipmaps.length;Fe++)ge(Q.__webglFramebuffer[Ne][Fe],D,R,s.COLOR_ATTACHMENT0,s.TEXTURE_CUBE_MAP_POSITIVE_X+Ne,Fe);else ge(Q.__webglFramebuffer[Ne],D,R,s.COLOR_ATTACHMENT0,s.TEXTURE_CUBE_MAP_POSITIVE_X+Ne,0);S(R)&&p(s.TEXTURE_CUBE_MAP),t.unbindTexture()}else if(Xe){for(let Ne=0,Fe=_e.length;Ne<Fe;Ne++){const xt=_e[Ne],Me=r.get(xt);t.bindTexture(s.TEXTURE_2D,Me.__webglTexture),re(s.TEXTURE_2D,xt),ge(Q.__webglFramebuffer,D,xt,s.COLOR_ATTACHMENT0+Ne,s.TEXTURE_2D,0),S(xt)&&p(s.TEXTURE_2D)}t.unbindTexture()}else{let Ne=s.TEXTURE_2D;if((D.isWebGL3DRenderTarget||D.isWebGLArrayRenderTarget)&&(Ne=D.isWebGL3DRenderTarget?s.TEXTURE_3D:s.TEXTURE_2D_ARRAY),t.bindTexture(Ne,xe.__webglTexture),re(Ne,R),R.mipmaps&&R.mipmaps.length>0)for(let Fe=0;Fe<R.mipmaps.length;Fe++)ge(Q.__webglFramebuffer[Fe],D,R,s.COLOR_ATTACHMENT0,Ne,Fe);else ge(Q.__webglFramebuffer,D,R,s.COLOR_ATTACHMENT0,Ne,0);S(R)&&p(Ne),t.unbindTexture()}D.depthBuffer&&be(D)}function gt(D){const R=D.textures;for(let Q=0,xe=R.length;Q<xe;Q++){const _e=R[Q];if(S(_e)){const pe=N(D),Xe=r.get(_e).__webglTexture;t.bindTexture(pe,Xe),p(pe),t.unbindTexture()}}}const Lt=[],X=[];function qt(D){if(D.samples>0){if(ht(D)===!1){const R=D.textures,Q=D.width,xe=D.height;let _e=s.COLOR_BUFFER_BIT;const pe=D.stencilBuffer?s.DEPTH_STENCIL_ATTACHMENT:s.DEPTH_ATTACHMENT,Xe=r.get(D),Ne=R.length>1;if(Ne)for(let Fe=0;Fe<R.length;Fe++)t.bindFramebuffer(s.FRAMEBUFFER,Xe.__webglMultisampledFramebuffer),s.framebufferRenderbuffer(s.FRAMEBUFFER,s.COLOR_ATTACHMENT0+Fe,s.RENDERBUFFER,null),t.bindFramebuffer(s.FRAMEBUFFER,Xe.__webglFramebuffer),s.framebufferTexture2D(s.DRAW_FRAMEBUFFER,s.COLOR_ATTACHMENT0+Fe,s.TEXTURE_2D,null,0);t.bindFramebuffer(s.READ_FRAMEBUFFER,Xe.__webglMultisampledFramebuffer),t.bindFramebuffer(s.DRAW_FRAMEBUFFER,Xe.__webglFramebuffer);for(let Fe=0;Fe<R.length;Fe++){if(D.resolveDepthBuffer&&(D.depthBuffer&&(_e|=s.DEPTH_BUFFER_BIT),D.stencilBuffer&&D.resolveStencilBuffer&&(_e|=s.STENCIL_BUFFER_BIT)),Ne){s.framebufferRenderbuffer(s.READ_FRAMEBUFFER,s.COLOR_ATTACHMENT0,s.RENDERBUFFER,Xe.__webglColorRenderbuffer[Fe]);const xt=r.get(R[Fe]).__webglTexture;s.framebufferTexture2D(s.DRAW_FRAMEBUFFER,s.COLOR_ATTACHMENT0,s.TEXTURE_2D,xt,0)}s.blitFramebuffer(0,0,Q,xe,0,0,Q,xe,_e,s.NEAREST),h===!0&&(Lt.length=0,X.length=0,Lt.push(s.COLOR_ATTACHMENT0+Fe),D.depthBuffer&&D.resolveDepthBuffer===!1&&(Lt.push(pe),X.push(pe),s.invalidateFramebuffer(s.DRAW_FRAMEBUFFER,X)),s.invalidateFramebuffer(s.READ_FRAMEBUFFER,Lt))}if(t.bindFramebuffer(s.READ_FRAMEBUFFER,null),t.bindFramebuffer(s.DRAW_FRAMEBUFFER,null),Ne)for(let Fe=0;Fe<R.length;Fe++){t.bindFramebuffer(s.FRAMEBUFFER,Xe.__webglMultisampledFramebuffer),s.framebufferRenderbuffer(s.FRAMEBUFFER,s.COLOR_ATTACHMENT0+Fe,s.RENDERBUFFER,Xe.__webglColorRenderbuffer[Fe]);const xt=r.get(R[Fe]).__webglTexture;t.bindFramebuffer(s.FRAMEBUFFER,Xe.__webglFramebuffer),s.framebufferTexture2D(s.DRAW_FRAMEBUFFER,s.COLOR_ATTACHMENT0+Fe,s.TEXTURE_2D,xt,0)}t.bindFramebuffer(s.DRAW_FRAMEBUFFER,Xe.__webglMultisampledFramebuffer)}else if(D.depthBuffer&&D.resolveDepthBuffer===!1&&h){const R=D.stencilBuffer?s.DEPTH_STENCIL_ATTACHMENT:s.DEPTH_ATTACHMENT;s.invalidateFramebuffer(s.DRAW_FRAMEBUFFER,[R])}}}function pt(D){return Math.min(o.maxSamples,D.samples)}function ht(D){const R=r.get(D);return D.samples>0&&e.has("WEBGL_multisampled_render_to_texture")===!0&&R.__useRenderToTexture!==!1}function Je(D){const R=d.render.frame;v.get(D)!==R&&(v.set(D,R),D.update())}function Dt(D,R){const Q=D.colorSpace,xe=D.format,_e=D.type;return D.isCompressedTexture===!0||D.isVideoTexture===!0||Q!==yo&&Q!==Dr&&(At.getTransfer(Q)===Ut?(xe!==Mi||_e!==rr)&&console.warn("THREE.WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType."):console.error("THREE.WebGLTextures: Unsupported texture color space:",Q)),R}function Ze(D){return typeof HTMLImageElement<"u"&&D instanceof HTMLImageElement?(g.width=D.naturalWidth||D.width,g.height=D.naturalHeight||D.height):typeof VideoFrame<"u"&&D instanceof VideoFrame?(g.width=D.displayWidth,g.height=D.displayHeight):(g.width=D.width,g.height=D.height),g}this.allocateTextureUnit=q,this.resetTextureUnits=ee,this.setTexture2D=he,this.setTexture2DArray=se,this.setTexture3D=ue,this.setTextureCube=j,this.rebindTextures=We,this.setupRenderTarget=wt,this.updateRenderTargetMipmap=gt,this.updateMultisampleRenderTarget=qt,this.setupDepthRenderbuffer=be,this.setupFrameBufferTexture=ge,this.useMultisampledRTT=ht}function jw(s,e){function t(r,o=Dr){let l;const d=At.getTransfer(o);if(r===rr)return s.UNSIGNED_BYTE;if(r===qh)return s.UNSIGNED_SHORT_4_4_4_4;if(r===Kh)return s.UNSIGNED_SHORT_5_5_5_1;if(r===Cg)return s.UNSIGNED_INT_5_9_9_9_REV;if(r===Tg)return s.BYTE;if(r===Ag)return s.SHORT;if(r===xa)return s.UNSIGNED_SHORT;if(r===$h)return s.INT;if(r===us)return s.UNSIGNED_INT;if(r===er)return s.FLOAT;if(r===Ea)return s.HALF_FLOAT;if(r===Rg)return s.ALPHA;if(r===Ng)return s.RGB;if(r===Mi)return s.RGBA;if(r===Pg)return s.LUMINANCE;if(r===Lg)return s.LUMINANCE_ALPHA;if(r===uo)return s.DEPTH_COMPONENT;if(r===xo)return s.DEPTH_STENCIL;if(r===Dg)return s.RED;if(r===Zh)return s.RED_INTEGER;if(r===Ig)return s.RG;if(r===Jh)return s.RG_INTEGER;if(r===Qh)return s.RGBA_INTEGER;if(r===ac||r===lc||r===cc||r===uc)if(d===Ut)if(l=e.get("WEBGL_compressed_texture_s3tc_srgb"),l!==null){if(r===ac)return l.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(r===lc)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(r===cc)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(r===uc)return l.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(l=e.get("WEBGL_compressed_texture_s3tc"),l!==null){if(r===ac)return l.COMPRESSED_RGB_S3TC_DXT1_EXT;if(r===lc)return l.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(r===cc)return l.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(r===uc)return l.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(r===ch||r===uh||r===dh||r===hh)if(l=e.get("WEBGL_compressed_texture_pvrtc"),l!==null){if(r===ch)return l.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(r===uh)return l.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(r===dh)return l.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(r===hh)return l.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(r===fh||r===ph||r===mh)if(l=e.get("WEBGL_compressed_texture_etc"),l!==null){if(r===fh||r===ph)return d===Ut?l.COMPRESSED_SRGB8_ETC2:l.COMPRESSED_RGB8_ETC2;if(r===mh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:l.COMPRESSED_RGBA8_ETC2_EAC}else return null;if(r===gh||r===xh||r===vh||r===_h||r===yh||r===Sh||r===Mh||r===Eh||r===wh||r===bh||r===Th||r===Ah||r===Ch||r===Rh)if(l=e.get("WEBGL_compressed_texture_astc"),l!==null){if(r===gh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:l.COMPRESSED_RGBA_ASTC_4x4_KHR;if(r===xh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:l.COMPRESSED_RGBA_ASTC_5x4_KHR;if(r===vh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:l.COMPRESSED_RGBA_ASTC_5x5_KHR;if(r===_h)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:l.COMPRESSED_RGBA_ASTC_6x5_KHR;if(r===yh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:l.COMPRESSED_RGBA_ASTC_6x6_KHR;if(r===Sh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:l.COMPRESSED_RGBA_ASTC_8x5_KHR;if(r===Mh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:l.COMPRESSED_RGBA_ASTC_8x6_KHR;if(r===Eh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:l.COMPRESSED_RGBA_ASTC_8x8_KHR;if(r===wh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:l.COMPRESSED_RGBA_ASTC_10x5_KHR;if(r===bh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:l.COMPRESSED_RGBA_ASTC_10x6_KHR;if(r===Th)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:l.COMPRESSED_RGBA_ASTC_10x8_KHR;if(r===Ah)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:l.COMPRESSED_RGBA_ASTC_10x10_KHR;if(r===Ch)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:l.COMPRESSED_RGBA_ASTC_12x10_KHR;if(r===Rh)return d===Ut?l.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:l.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(r===dc||r===Nh||r===Ph)if(l=e.get("EXT_texture_compression_bptc"),l!==null){if(r===dc)return d===Ut?l.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:l.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(r===Nh)return l.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(r===Ph)return l.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(r===Ug||r===Lh||r===Dh||r===Ih)if(l=e.get("EXT_texture_compression_rgtc"),l!==null){if(r===dc)return l.COMPRESSED_RED_RGTC1_EXT;if(r===Lh)return l.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(r===Dh)return l.COMPRESSED_RED_GREEN_RGTC2_EXT;if(r===Ih)return l.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return r===go?s.UNSIGNED_INT_24_8:s[r]!==void 0?s[r]:null}return{convert:t}}class Vw extends li{constructor(e=[]){super(),this.isArrayCamera=!0,this.cameras=e}}class ui extends cn{constructor(){super(),this.isGroup=!0,this.type="Group"}}const Gw={type:"move"};class Hd{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new ui,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new ui,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new V,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new V),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new ui,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new V,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new V),this._grip}dispatchEvent(e){return this._targetRay!==null&&this._targetRay.dispatchEvent(e),this._grip!==null&&this._grip.dispatchEvent(e),this._hand!==null&&this._hand.dispatchEvent(e),this}connect(e){if(e&&e.hand){const t=this._hand;if(t)for(const r of e.hand.values())this._getHandJoint(t,r)}return this.dispatchEvent({type:"connected",data:e}),this}disconnect(e){return this.dispatchEvent({type:"disconnected",data:e}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(e,t,r){let o=null,l=null,d=null;const u=this._targetRay,h=this._grip,g=this._hand;if(e&&t.session.visibilityState!=="visible-blurred"){if(g&&e.hand){d=!0;for(const w of e.hand.values()){const S=t.getJointPose(w,r),p=this._getHandJoint(g,w);S!==null&&(p.matrix.fromArray(S.transform.matrix),p.matrix.decompose(p.position,p.rotation,p.scale),p.matrixWorldNeedsUpdate=!0,p.jointRadius=S.radius),p.visible=S!==null}const v=g.joints["index-finger-tip"],_=g.joints["thumb-tip"],y=v.position.distanceTo(_.position),M=.02,E=.005;g.inputState.pinching&&y>M+E?(g.inputState.pinching=!1,this.dispatchEvent({type:"pinchend",handedness:e.handedness,target:this})):!g.inputState.pinching&&y<=M-E&&(g.inputState.pinching=!0,this.dispatchEvent({type:"pinchstart",handedness:e.handedness,target:this}))}else h!==null&&e.gripSpace&&(l=t.getPose(e.gripSpace,r),l!==null&&(h.matrix.fromArray(l.transform.matrix),h.matrix.decompose(h.position,h.rotation,h.scale),h.matrixWorldNeedsUpdate=!0,l.linearVelocity?(h.hasLinearVelocity=!0,h.linearVelocity.copy(l.linearVelocity)):h.hasLinearVelocity=!1,l.angularVelocity?(h.hasAngularVelocity=!0,h.angularVelocity.copy(l.angularVelocity)):h.hasAngularVelocity=!1));u!==null&&(o=t.getPose(e.targetRaySpace,r),o===null&&l!==null&&(o=l),o!==null&&(u.matrix.fromArray(o.transform.matrix),u.matrix.decompose(u.position,u.rotation,u.scale),u.matrixWorldNeedsUpdate=!0,o.linearVelocity?(u.hasLinearVelocity=!0,u.linearVelocity.copy(o.linearVelocity)):u.hasLinearVelocity=!1,o.angularVelocity?(u.hasAngularVelocity=!0,u.angularVelocity.copy(o.angularVelocity)):u.hasAngularVelocity=!1,this.dispatchEvent(Gw)))}return u!==null&&(u.visible=o!==null),h!==null&&(h.visible=l!==null),g!==null&&(g.visible=d!==null),this}_getHandJoint(e,t){if(e.joints[t.jointName]===void 0){const r=new ui;r.matrixAutoUpdate=!1,r.visible=!1,e.joints[t.jointName]=r,e.add(r)}return e.joints[t.jointName]}}const Ww=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,Xw=`
uniform sampler2DArray depthColor;
uniform float depthWidth;
uniform float depthHeight;

void main() {

	vec2 coord = vec2( gl_FragCoord.x / depthWidth, gl_FragCoord.y / depthHeight );

	if ( coord.x >= 1.0 ) {

		gl_FragDepth = texture( depthColor, vec3( coord.x - 1.0, coord.y, 1 ) ).r;

	} else {

		gl_FragDepth = texture( depthColor, vec3( coord.x, coord.y, 0 ) ).r;

	}

}`;class Yw{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(e,t,r){if(this.texture===null){const o=new In,l=e.properties.get(o);l.__webglTexture=t.texture,(t.depthNear!=r.depthNear||t.depthFar!=r.depthFar)&&(this.depthNear=t.depthNear,this.depthFar=t.depthFar),this.texture=o}}getMesh(e){if(this.texture!==null&&this.mesh===null){const t=e.cameras[0].viewport,r=new Fr({vertexShader:Ww,fragmentShader:Xw,uniforms:{depthColor:{value:this.texture},depthWidth:{value:t.z},depthHeight:{value:t.w}}});this.mesh=new vt(new fs(20,20),r)}return this.mesh}reset(){this.texture=null,this.mesh=null}getDepthTexture(){return this.texture}}class $w extends ms{constructor(e,t){super();const r=this;let o=null,l=1,d=null,u="local-floor",h=1,g=null,v=null,_=null,y=null,M=null,E=null;const w=new Yw,S=t.getContextAttributes();let p=null,N=null;const C=[],T=[],B=new Ce;let O=null;const I=new li;I.viewport=new Jt;const U=new li;U.viewport=new Jt;const P=[I,U],b=new Vw;let z=null,ee=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(Z){let ce=C[Z];return ce===void 0&&(ce=new Hd,C[Z]=ce),ce.getTargetRaySpace()},this.getControllerGrip=function(Z){let ce=C[Z];return ce===void 0&&(ce=new Hd,C[Z]=ce),ce.getGripSpace()},this.getHand=function(Z){let ce=C[Z];return ce===void 0&&(ce=new Hd,C[Z]=ce),ce.getHandSpace()};function q(Z){const ce=T.indexOf(Z.inputSource);if(ce===-1)return;const ge=C[ce];ge!==void 0&&(ge.update(Z.inputSource,Z.frame,g||d),ge.dispatchEvent({type:Z.type,data:Z.inputSource}))}function le(){o.removeEventListener("select",q),o.removeEventListener("selectstart",q),o.removeEventListener("selectend",q),o.removeEventListener("squeeze",q),o.removeEventListener("squeezestart",q),o.removeEventListener("squeezeend",q),o.removeEventListener("end",le),o.removeEventListener("inputsourceschange",he);for(let Z=0;Z<C.length;Z++){const ce=T[Z];ce!==null&&(T[Z]=null,C[Z].disconnect(ce))}z=null,ee=null,w.reset(),e.setRenderTarget(p),M=null,y=null,_=null,o=null,N=null,Re.stop(),r.isPresenting=!1,e.setPixelRatio(O),e.setSize(B.width,B.height,!1),r.dispatchEvent({type:"sessionend"})}this.setFramebufferScaleFactor=function(Z){l=Z,r.isPresenting===!0&&console.warn("THREE.WebXRManager: Cannot change framebuffer scale while presenting.")},this.setReferenceSpaceType=function(Z){u=Z,r.isPresenting===!0&&console.warn("THREE.WebXRManager: Cannot change reference space type while presenting.")},this.getReferenceSpace=function(){return g||d},this.setReferenceSpace=function(Z){g=Z},this.getBaseLayer=function(){return y!==null?y:M},this.getBinding=function(){return _},this.getFrame=function(){return E},this.getSession=function(){return o},this.setSession=async function(Z){if(o=Z,o!==null){if(p=e.getRenderTarget(),o.addEventListener("select",q),o.addEventListener("selectstart",q),o.addEventListener("selectend",q),o.addEventListener("squeeze",q),o.addEventListener("squeezestart",q),o.addEventListener("squeezeend",q),o.addEventListener("end",le),o.addEventListener("inputsourceschange",he),S.xrCompatible!==!0&&await t.makeXRCompatible(),O=e.getPixelRatio(),e.getSize(B),o.renderState.layers===void 0){const ce={antialias:S.antialias,alpha:!0,depth:S.depth,stencil:S.stencil,framebufferScaleFactor:l};M=new XRWebGLLayer(o,t,ce),o.updateRenderState({baseLayer:M}),e.setPixelRatio(1),e.setSize(M.framebufferWidth,M.framebufferHeight,!1),N=new ds(M.framebufferWidth,M.framebufferHeight,{format:Mi,type:rr,colorSpace:e.outputColorSpace,stencilBuffer:S.stencil})}else{let ce=null,ge=null,fe=null;S.depth&&(fe=S.stencil?t.DEPTH24_STENCIL8:t.DEPTH_COMPONENT24,ce=S.stencil?xo:uo,ge=S.stencil?go:us);const Ae={colorFormat:t.RGBA8,depthFormat:fe,scaleFactor:l};_=new XRWebGLBinding(o,t),y=_.createProjectionLayer(Ae),o.updateRenderState({layers:[y]}),e.setPixelRatio(1),e.setSize(y.textureWidth,y.textureHeight,!1),N=new ds(y.textureWidth,y.textureHeight,{format:Mi,type:rr,depthTexture:new qg(y.textureWidth,y.textureHeight,ge,void 0,void 0,void 0,void 0,void 0,void 0,ce),stencilBuffer:S.stencil,colorSpace:e.outputColorSpace,samples:S.antialias?4:0,resolveDepthBuffer:y.ignoreDepthValues===!1})}N.isXRRenderTarget=!0,this.setFoveation(h),g=null,d=await o.requestReferenceSpace(u),Re.setContext(o),Re.start(),r.isPresenting=!0,r.dispatchEvent({type:"sessionstart"})}},this.getEnvironmentBlendMode=function(){if(o!==null)return o.environmentBlendMode},this.getDepthTexture=function(){return w.getDepthTexture()};function he(Z){for(let ce=0;ce<Z.removed.length;ce++){const ge=Z.removed[ce],fe=T.indexOf(ge);fe>=0&&(T[fe]=null,C[fe].disconnect(ge))}for(let ce=0;ce<Z.added.length;ce++){const ge=Z.added[ce];let fe=T.indexOf(ge);if(fe===-1){for(let be=0;be<C.length;be++)if(be>=T.length){T.push(ge),fe=be;break}else if(T[be]===null){T[be]=ge,fe=be;break}if(fe===-1)break}const Ae=C[fe];Ae&&Ae.connect(ge)}}const se=new V,ue=new V;function j(Z,ce,ge){se.setFromMatrixPosition(ce.matrixWorld),ue.setFromMatrixPosition(ge.matrixWorld);const fe=se.distanceTo(ue),Ae=ce.projectionMatrix.elements,be=ge.projectionMatrix.elements,We=Ae[14]/(Ae[10]-1),wt=Ae[14]/(Ae[10]+1),gt=(Ae[9]+1)/Ae[5],Lt=(Ae[9]-1)/Ae[5],X=(Ae[8]-1)/Ae[0],qt=(be[8]+1)/be[0],pt=We*X,ht=We*qt,Je=fe/(-X+qt),Dt=Je*-X;if(ce.matrixWorld.decompose(Z.position,Z.quaternion,Z.scale),Z.translateX(Dt),Z.translateZ(Je),Z.matrixWorld.compose(Z.position,Z.quaternion,Z.scale),Z.matrixWorldInverse.copy(Z.matrixWorld).invert(),Ae[10]===-1)Z.projectionMatrix.copy(ce.projectionMatrix),Z.projectionMatrixInverse.copy(ce.projectionMatrixInverse);else{const Ze=We+Je,D=wt+Je,R=pt-Dt,Q=ht+(fe-Dt),xe=gt*wt/D*Ze,_e=Lt*wt/D*Ze;Z.projectionMatrix.makePerspective(R,Q,xe,_e,Ze,D),Z.projectionMatrixInverse.copy(Z.projectionMatrix).invert()}}function de(Z,ce){ce===null?Z.matrixWorld.copy(Z.matrix):Z.matrixWorld.multiplyMatrices(ce.matrixWorld,Z.matrix),Z.matrixWorldInverse.copy(Z.matrixWorld).invert()}this.updateCamera=function(Z){if(o===null)return;let ce=Z.near,ge=Z.far;w.texture!==null&&(w.depthNear>0&&(ce=w.depthNear),w.depthFar>0&&(ge=w.depthFar)),b.near=U.near=I.near=ce,b.far=U.far=I.far=ge,(z!==b.near||ee!==b.far)&&(o.updateRenderState({depthNear:b.near,depthFar:b.far}),z=b.near,ee=b.far),I.layers.mask=Z.layers.mask|2,U.layers.mask=Z.layers.mask|4,b.layers.mask=I.layers.mask|U.layers.mask;const fe=Z.parent,Ae=b.cameras;de(b,fe);for(let be=0;be<Ae.length;be++)de(Ae[be],fe);Ae.length===2?j(b,I,U):b.projectionMatrix.copy(I.projectionMatrix),oe(Z,b,fe)};function oe(Z,ce,ge){ge===null?Z.matrix.copy(ce.matrixWorld):(Z.matrix.copy(ge.matrixWorld),Z.matrix.invert(),Z.matrix.multiply(ce.matrixWorld)),Z.matrix.decompose(Z.position,Z.quaternion,Z.scale),Z.updateMatrixWorld(!0),Z.projectionMatrix.copy(ce.projectionMatrix),Z.projectionMatrixInverse.copy(ce.projectionMatrixInverse),Z.isPerspectiveCamera&&(Z.fov=Oh*2*Math.atan(1/Z.projectionMatrix.elements[5]),Z.zoom=1)}this.getCamera=function(){return b},this.getFoveation=function(){if(!(y===null&&M===null))return h},this.setFoveation=function(Z){h=Z,y!==null&&(y.fixedFoveation=Z),M!==null&&M.fixedFoveation!==void 0&&(M.fixedFoveation=Z)},this.hasDepthSensing=function(){return w.texture!==null},this.getDepthSensingMesh=function(){return w.getMesh(b)};let F=null;function re(Z,ce){if(v=ce.getViewerPose(g||d),E=ce,v!==null){const ge=v.views;M!==null&&(e.setRenderTargetFramebuffer(N,M.framebuffer),e.setRenderTarget(N));let fe=!1;ge.length!==b.cameras.length&&(b.cameras.length=0,fe=!0);for(let be=0;be<ge.length;be++){const We=ge[be];let wt=null;if(M!==null)wt=M.getViewport(We);else{const Lt=_.getViewSubImage(y,We);wt=Lt.viewport,be===0&&(e.setRenderTargetTextures(N,Lt.colorTexture,y.ignoreDepthValues?void 0:Lt.depthStencilTexture),e.setRenderTarget(N))}let gt=P[be];gt===void 0&&(gt=new li,gt.layers.enable(be),gt.viewport=new Jt,P[be]=gt),gt.matrix.fromArray(We.transform.matrix),gt.matrix.decompose(gt.position,gt.quaternion,gt.scale),gt.projectionMatrix.fromArray(We.projectionMatrix),gt.projectionMatrixInverse.copy(gt.projectionMatrix).invert(),gt.viewport.set(wt.x,wt.y,wt.width,wt.height),be===0&&(b.matrix.copy(gt.matrix),b.matrix.decompose(b.position,b.quaternion,b.scale)),fe===!0&&b.cameras.push(gt)}const Ae=o.enabledFeatures;if(Ae&&Ae.includes("depth-sensing")){const be=_.getDepthInformation(ge[0]);be&&be.isValid&&be.texture&&w.init(e,be,o.renderState)}}for(let ge=0;ge<C.length;ge++){const fe=T[ge],Ae=C[ge];fe!==null&&Ae!==void 0&&Ae.update(fe,ce,g||d)}F&&F(Z,ce),ce.detectedPlanes&&r.dispatchEvent({type:"planesdetected",data:ce}),E=null}const Re=new Yg;Re.setAnimationLoop(re),this.setAnimationLoop=function(Z){F=Z},this.dispose=function(){}}}const rs=new Ii,qw=new Bt;function Kw(s,e){function t(S,p){S.matrixAutoUpdate===!0&&S.updateMatrix(),p.value.copy(S.matrix)}function r(S,p){p.color.getRGB(S.fogColor.value,Gg(s)),p.isFog?(S.fogNear.value=p.near,S.fogFar.value=p.far):p.isFogExp2&&(S.fogDensity.value=p.density)}function o(S,p,N,C,T){p.isMeshBasicMaterial||p.isMeshLambertMaterial?l(S,p):p.isMeshToonMaterial?(l(S,p),_(S,p)):p.isMeshPhongMaterial?(l(S,p),v(S,p)):p.isMeshStandardMaterial?(l(S,p),y(S,p),p.isMeshPhysicalMaterial&&M(S,p,T)):p.isMeshMatcapMaterial?(l(S,p),E(S,p)):p.isMeshDepthMaterial?l(S,p):p.isMeshDistanceMaterial?(l(S,p),w(S,p)):p.isMeshNormalMaterial?l(S,p):p.isLineBasicMaterial?(d(S,p),p.isLineDashedMaterial&&u(S,p)):p.isPointsMaterial?h(S,p,N,C):p.isSpriteMaterial?g(S,p):p.isShadowMaterial?(S.color.value.copy(p.color),S.opacity.value=p.opacity):p.isShaderMaterial&&(p.uniformsNeedUpdate=!1)}function l(S,p){S.opacity.value=p.opacity,p.color&&S.diffuse.value.copy(p.color),p.emissive&&S.emissive.value.copy(p.emissive).multiplyScalar(p.emissiveIntensity),p.map&&(S.map.value=p.map,t(p.map,S.mapTransform)),p.alphaMap&&(S.alphaMap.value=p.alphaMap,t(p.alphaMap,S.alphaMapTransform)),p.bumpMap&&(S.bumpMap.value=p.bumpMap,t(p.bumpMap,S.bumpMapTransform),S.bumpScale.value=p.bumpScale,p.side===Gn&&(S.bumpScale.value*=-1)),p.normalMap&&(S.normalMap.value=p.normalMap,t(p.normalMap,S.normalMapTransform),S.normalScale.value.copy(p.normalScale),p.side===Gn&&S.normalScale.value.negate()),p.displacementMap&&(S.displacementMap.value=p.displacementMap,t(p.displacementMap,S.displacementMapTransform),S.displacementScale.value=p.displacementScale,S.displacementBias.value=p.displacementBias),p.emissiveMap&&(S.emissiveMap.value=p.emissiveMap,t(p.emissiveMap,S.emissiveMapTransform)),p.specularMap&&(S.specularMap.value=p.specularMap,t(p.specularMap,S.specularMapTransform)),p.alphaTest>0&&(S.alphaTest.value=p.alphaTest);const N=e.get(p),C=N.envMap,T=N.envMapRotation;C&&(S.envMap.value=C,rs.copy(T),rs.x*=-1,rs.y*=-1,rs.z*=-1,C.isCubeTexture&&C.isRenderTargetTexture===!1&&(rs.y*=-1,rs.z*=-1),S.envMapRotation.value.setFromMatrix4(qw.makeRotationFromEuler(rs)),S.flipEnvMap.value=C.isCubeTexture&&C.isRenderTargetTexture===!1?-1:1,S.reflectivity.value=p.reflectivity,S.ior.value=p.ior,S.refractionRatio.value=p.refractionRatio),p.lightMap&&(S.lightMap.value=p.lightMap,S.lightMapIntensity.value=p.lightMapIntensity,t(p.lightMap,S.lightMapTransform)),p.aoMap&&(S.aoMap.value=p.aoMap,S.aoMapIntensity.value=p.aoMapIntensity,t(p.aoMap,S.aoMapTransform))}function d(S,p){S.diffuse.value.copy(p.color),S.opacity.value=p.opacity,p.map&&(S.map.value=p.map,t(p.map,S.mapTransform))}function u(S,p){S.dashSize.value=p.dashSize,S.totalSize.value=p.dashSize+p.gapSize,S.scale.value=p.scale}function h(S,p,N,C){S.diffuse.value.copy(p.color),S.opacity.value=p.opacity,S.size.value=p.size*N,S.scale.value=C*.5,p.map&&(S.map.value=p.map,t(p.map,S.uvTransform)),p.alphaMap&&(S.alphaMap.value=p.alphaMap,t(p.alphaMap,S.alphaMapTransform)),p.alphaTest>0&&(S.alphaTest.value=p.alphaTest)}function g(S,p){S.diffuse.value.copy(p.color),S.opacity.value=p.opacity,S.rotation.value=p.rotation,p.map&&(S.map.value=p.map,t(p.map,S.mapTransform)),p.alphaMap&&(S.alphaMap.value=p.alphaMap,t(p.alphaMap,S.alphaMapTransform)),p.alphaTest>0&&(S.alphaTest.value=p.alphaTest)}function v(S,p){S.specular.value.copy(p.specular),S.shininess.value=Math.max(p.shininess,1e-4)}function _(S,p){p.gradientMap&&(S.gradientMap.value=p.gradientMap)}function y(S,p){S.metalness.value=p.metalness,p.metalnessMap&&(S.metalnessMap.value=p.metalnessMap,t(p.metalnessMap,S.metalnessMapTransform)),S.roughness.value=p.roughness,p.roughnessMap&&(S.roughnessMap.value=p.roughnessMap,t(p.roughnessMap,S.roughnessMapTransform)),p.envMap&&(S.envMapIntensity.value=p.envMapIntensity)}function M(S,p,N){S.ior.value=p.ior,p.sheen>0&&(S.sheenColor.value.copy(p.sheenColor).multiplyScalar(p.sheen),S.sheenRoughness.value=p.sheenRoughness,p.sheenColorMap&&(S.sheenColorMap.value=p.sheenColorMap,t(p.sheenColorMap,S.sheenColorMapTransform)),p.sheenRoughnessMap&&(S.sheenRoughnessMap.value=p.sheenRoughnessMap,t(p.sheenRoughnessMap,S.sheenRoughnessMapTransform))),p.clearcoat>0&&(S.clearcoat.value=p.clearcoat,S.clearcoatRoughness.value=p.clearcoatRoughness,p.clearcoatMap&&(S.clearcoatMap.value=p.clearcoatMap,t(p.clearcoatMap,S.clearcoatMapTransform)),p.clearcoatRoughnessMap&&(S.clearcoatRoughnessMap.value=p.clearcoatRoughnessMap,t(p.clearcoatRoughnessMap,S.clearcoatRoughnessMapTransform)),p.clearcoatNormalMap&&(S.clearcoatNormalMap.value=p.clearcoatNormalMap,t(p.clearcoatNormalMap,S.clearcoatNormalMapTransform),S.clearcoatNormalScale.value.copy(p.clearcoatNormalScale),p.side===Gn&&S.clearcoatNormalScale.value.negate())),p.dispersion>0&&(S.dispersion.value=p.dispersion),p.iridescence>0&&(S.iridescence.value=p.iridescence,S.iridescenceIOR.value=p.iridescenceIOR,S.iridescenceThicknessMinimum.value=p.iridescenceThicknessRange[0],S.iridescenceThicknessMaximum.value=p.iridescenceThicknessRange[1],p.iridescenceMap&&(S.iridescenceMap.value=p.iridescenceMap,t(p.iridescenceMap,S.iridescenceMapTransform)),p.iridescenceThicknessMap&&(S.iridescenceThicknessMap.value=p.iridescenceThicknessMap,t(p.iridescenceThicknessMap,S.iridescenceThicknessMapTransform))),p.transmission>0&&(S.transmission.value=p.transmission,S.transmissionSamplerMap.value=N.texture,S.transmissionSamplerSize.value.set(N.width,N.height),p.transmissionMap&&(S.transmissionMap.value=p.transmissionMap,t(p.transmissionMap,S.transmissionMapTransform)),S.thickness.value=p.thickness,p.thicknessMap&&(S.thicknessMap.value=p.thicknessMap,t(p.thicknessMap,S.thicknessMapTransform)),S.attenuationDistance.value=p.attenuationDistance,S.attenuationColor.value.copy(p.attenuationColor)),p.anisotropy>0&&(S.anisotropyVector.value.set(p.anisotropy*Math.cos(p.anisotropyRotation),p.anisotropy*Math.sin(p.anisotropyRotation)),p.anisotropyMap&&(S.anisotropyMap.value=p.anisotropyMap,t(p.anisotropyMap,S.anisotropyMapTransform))),S.specularIntensity.value=p.specularIntensity,S.specularColor.value.copy(p.specularColor),p.specularColorMap&&(S.specularColorMap.value=p.specularColorMap,t(p.specularColorMap,S.specularColorMapTransform)),p.specularIntensityMap&&(S.specularIntensityMap.value=p.specularIntensityMap,t(p.specularIntensityMap,S.specularIntensityMapTransform))}function E(S,p){p.matcap&&(S.matcap.value=p.matcap)}function w(S,p){const N=e.get(p).light;S.referencePosition.value.setFromMatrixPosition(N.matrixWorld),S.nearDistance.value=N.shadow.camera.near,S.farDistance.value=N.shadow.camera.far}return{refreshFogUniforms:r,refreshMaterialUniforms:o}}function Zw(s,e,t,r){let o={},l={},d=[];const u=s.getParameter(s.MAX_UNIFORM_BUFFER_BINDINGS);function h(N,C){const T=C.program;r.uniformBlockBinding(N,T)}function g(N,C){let T=o[N.id];T===void 0&&(E(N),T=v(N),o[N.id]=T,N.addEventListener("dispose",S));const B=C.program;r.updateUBOMapping(N,B);const O=e.render.frame;l[N.id]!==O&&(y(N),l[N.id]=O)}function v(N){const C=_();N.__bindingPointIndex=C;const T=s.createBuffer(),B=N.__size,O=N.usage;return s.bindBuffer(s.UNIFORM_BUFFER,T),s.bufferData(s.UNIFORM_BUFFER,B,O),s.bindBuffer(s.UNIFORM_BUFFER,null),s.bindBufferBase(s.UNIFORM_BUFFER,C,T),T}function _(){for(let N=0;N<u;N++)if(d.indexOf(N)===-1)return d.push(N),N;return console.error("THREE.WebGLRenderer: Maximum number of simultaneously usable uniforms groups reached."),0}function y(N){const C=o[N.id],T=N.uniforms,B=N.__cache;s.bindBuffer(s.UNIFORM_BUFFER,C);for(let O=0,I=T.length;O<I;O++){const U=Array.isArray(T[O])?T[O]:[T[O]];for(let P=0,b=U.length;P<b;P++){const z=U[P];if(M(z,O,P,B)===!0){const ee=z.__offset,q=Array.isArray(z.value)?z.value:[z.value];let le=0;for(let he=0;he<q.length;he++){const se=q[he],ue=w(se);typeof se=="number"||typeof se=="boolean"?(z.__data[0]=se,s.bufferSubData(s.UNIFORM_BUFFER,ee+le,z.__data)):se.isMatrix3?(z.__data[0]=se.elements[0],z.__data[1]=se.elements[1],z.__data[2]=se.elements[2],z.__data[3]=0,z.__data[4]=se.elements[3],z.__data[5]=se.elements[4],z.__data[6]=se.elements[5],z.__data[7]=0,z.__data[8]=se.elements[6],z.__data[9]=se.elements[7],z.__data[10]=se.elements[8],z.__data[11]=0):(se.toArray(z.__data,le),le+=ue.storage/Float32Array.BYTES_PER_ELEMENT)}s.bufferSubData(s.UNIFORM_BUFFER,ee,z.__data)}}}s.bindBuffer(s.UNIFORM_BUFFER,null)}function M(N,C,T,B){const O=N.value,I=C+"_"+T;if(B[I]===void 0)return typeof O=="number"||typeof O=="boolean"?B[I]=O:B[I]=O.clone(),!0;{const U=B[I];if(typeof O=="number"||typeof O=="boolean"){if(U!==O)return B[I]=O,!0}else if(U.equals(O)===!1)return U.copy(O),!0}return!1}function E(N){const C=N.uniforms;let T=0;const B=16;for(let I=0,U=C.length;I<U;I++){const P=Array.isArray(C[I])?C[I]:[C[I]];for(let b=0,z=P.length;b<z;b++){const ee=P[b],q=Array.isArray(ee.value)?ee.value:[ee.value];for(let le=0,he=q.length;le<he;le++){const se=q[le],ue=w(se),j=T%B,de=j%ue.boundary,oe=j+de;T+=de,oe!==0&&B-oe<ue.storage&&(T+=B-oe),ee.__data=new Float32Array(ue.storage/Float32Array.BYTES_PER_ELEMENT),ee.__offset=T,T+=ue.storage}}}const O=T%B;return O>0&&(T+=B-O),N.__size=T,N.__cache={},this}function w(N){const C={boundary:0,storage:0};return typeof N=="number"||typeof N=="boolean"?(C.boundary=4,C.storage=4):N.isVector2?(C.boundary=8,C.storage=8):N.isVector3||N.isColor?(C.boundary=16,C.storage=12):N.isVector4?(C.boundary=16,C.storage=16):N.isMatrix3?(C.boundary=48,C.storage=48):N.isMatrix4?(C.boundary=64,C.storage=64):N.isTexture?console.warn("THREE.WebGLRenderer: Texture samplers can not be part of an uniforms group."):console.warn("THREE.WebGLRenderer: Unsupported uniform value type.",N),C}function S(N){const C=N.target;C.removeEventListener("dispose",S);const T=d.indexOf(C.__bindingPointIndex);d.splice(T,1),s.deleteBuffer(o[C.id]),delete o[C.id],delete l[C.id]}function p(){for(const N in o)s.deleteBuffer(o[N]);d=[],o={},l={}}return{bind:h,update:g,dispose:p}}class Jw{constructor(e={}){const{canvas:t=By(),context:r=null,depth:o=!0,stencil:l=!1,alpha:d=!1,antialias:u=!1,premultipliedAlpha:h=!0,preserveDrawingBuffer:g=!1,powerPreference:v="default",failIfMajorPerformanceCaveat:_=!1,reverseDepthBuffer:y=!1}=e;this.isWebGLRenderer=!0;let M;if(r!==null){if(typeof WebGLRenderingContext<"u"&&r instanceof WebGLRenderingContext)throw new Error("THREE.WebGLRenderer: WebGL 1 is not supported since r163.");M=r.getContextAttributes().alpha}else M=d;const E=new Uint32Array(4),w=new Int32Array(4);let S=null,p=null;const N=[],C=[];this.domElement=t,this.debug={checkShaderErrors:!0,onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this._outputColorSpace=ai,this.toneMapping=Ur,this.toneMappingExposure=1;const T=this;let B=!1,O=0,I=0,U=null,P=-1,b=null;const z=new Jt,ee=new Jt;let q=null;const le=new _t(0);let he=0,se=t.width,ue=t.height,j=1,de=null,oe=null;const F=new Jt(0,0,se,ue),re=new Jt(0,0,se,ue);let Re=!1;const Z=new tf;let ce=!1,ge=!1;const fe=new Bt,Ae=new Bt,be=new V,We=new Jt,wt={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0};let gt=!1;function Lt(){return U===null?j:1}let X=r;function qt(L,Y){return t.getContext(L,Y)}try{const L={alpha:!0,depth:o,stencil:l,antialias:u,premultipliedAlpha:h,preserveDrawingBuffer:g,powerPreference:v,failIfMajorPerformanceCaveat:_};if("setAttribute"in t&&t.setAttribute("data-engine",`three.js r${Yh}`),t.addEventListener("webglcontextlost",me,!1),t.addEventListener("webglcontextrestored",Ue,!1),t.addEventListener("webglcontextcreationerror",Ie,!1),X===null){const Y="webgl2";if(X=qt(Y,L),X===null)throw qt(Y)?new Error("Error creating WebGL context with your selected attributes."):new Error("Error creating WebGL context.")}}catch(L){throw console.error("THREE.WebGLRenderer: "+L.message),L}let pt,ht,Je,Dt,Ze,D,R,Q,xe,_e,pe,Xe,Ne,Fe,xt,Me,Be,tt,it,He,yt,lt,Pt,W;function Pe(){pt=new iE(X),pt.init(),lt=new jw(X,pt),ht=new ZM(X,pt,e,lt),Je=new zw(X,pt),ht.reverseDepthBuffer&&y&&Je.buffers.depth.setReversed(!0),Dt=new oE(X),Ze=new ww,D=new Hw(X,pt,Je,Ze,ht,lt,Dt),R=new QM(T),Q=new nE(T),xe=new f1(X),Pt=new qM(X,xe),_e=new rE(X,xe,Dt,Pt),pe=new lE(X,_e,xe,Dt),it=new aE(X,ht,D),Me=new JM(Ze),Xe=new Ew(T,R,Q,pt,ht,Pt,Me),Ne=new Kw(T,Ze),Fe=new Tw,xt=new Lw(pt),tt=new $M(T,R,Q,Je,pe,M,h),Be=new kw(T,pe,ht),W=new Zw(X,Dt,ht,Je),He=new KM(X,pt,Dt),yt=new sE(X,pt,Dt),Dt.programs=Xe.programs,T.capabilities=ht,T.extensions=pt,T.properties=Ze,T.renderLists=Fe,T.shadowMap=Be,T.state=Je,T.info=Dt}Pe();const ae=new $w(T,X);this.xr=ae,this.getContext=function(){return X},this.getContextAttributes=function(){return X.getContextAttributes()},this.forceContextLoss=function(){const L=pt.get("WEBGL_lose_context");L&&L.loseContext()},this.forceContextRestore=function(){const L=pt.get("WEBGL_lose_context");L&&L.restoreContext()},this.getPixelRatio=function(){return j},this.setPixelRatio=function(L){L!==void 0&&(j=L,this.setSize(se,ue,!1))},this.getSize=function(L){return L.set(se,ue)},this.setSize=function(L,Y,ne=!0){if(ae.isPresenting){console.warn("THREE.WebGLRenderer: Can't change size while VR device is presenting.");return}se=L,ue=Y,t.width=Math.floor(L*j),t.height=Math.floor(Y*j),ne===!0&&(t.style.width=L+"px",t.style.height=Y+"px"),this.setViewport(0,0,L,Y)},this.getDrawingBufferSize=function(L){return L.set(se*j,ue*j).floor()},this.setDrawingBufferSize=function(L,Y,ne){se=L,ue=Y,j=ne,t.width=Math.floor(L*ne),t.height=Math.floor(Y*ne),this.setViewport(0,0,L,Y)},this.getCurrentViewport=function(L){return L.copy(z)},this.getViewport=function(L){return L.copy(F)},this.setViewport=function(L,Y,ne,ie){L.isVector4?F.set(L.x,L.y,L.z,L.w):F.set(L,Y,ne,ie),Je.viewport(z.copy(F).multiplyScalar(j).round())},this.getScissor=function(L){return L.copy(re)},this.setScissor=function(L,Y,ne,ie){L.isVector4?re.set(L.x,L.y,L.z,L.w):re.set(L,Y,ne,ie),Je.scissor(ee.copy(re).multiplyScalar(j).round())},this.getScissorTest=function(){return Re},this.setScissorTest=function(L){Je.setScissorTest(Re=L)},this.setOpaqueSort=function(L){de=L},this.setTransparentSort=function(L){oe=L},this.getClearColor=function(L){return L.copy(tt.getClearColor())},this.setClearColor=function(){tt.setClearColor.apply(tt,arguments)},this.getClearAlpha=function(){return tt.getClearAlpha()},this.setClearAlpha=function(){tt.setClearAlpha.apply(tt,arguments)},this.clear=function(L=!0,Y=!0,ne=!0){let ie=0;if(L){let $=!1;if(U!==null){const Te=U.texture.format;$=Te===Qh||Te===Jh||Te===Zh}if($){const Te=U.texture.type,Ee=Te===rr||Te===us||Te===xa||Te===go||Te===qh||Te===Kh,Ye=tt.getClearColor(),Ve=tt.getClearAlpha(),rt=Ye.r,at=Ye.g,$e=Ye.b;Ee?(E[0]=rt,E[1]=at,E[2]=$e,E[3]=Ve,X.clearBufferuiv(X.COLOR,0,E)):(w[0]=rt,w[1]=at,w[2]=$e,w[3]=Ve,X.clearBufferiv(X.COLOR,0,w))}else ie|=X.COLOR_BUFFER_BIT}Y&&(ie|=X.DEPTH_BUFFER_BIT),ne&&(ie|=X.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),X.clear(ie)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.dispose=function(){t.removeEventListener("webglcontextlost",me,!1),t.removeEventListener("webglcontextrestored",Ue,!1),t.removeEventListener("webglcontextcreationerror",Ie,!1),Fe.dispose(),xt.dispose(),Ze.dispose(),R.dispose(),Q.dispose(),pe.dispose(),Pt.dispose(),W.dispose(),Xe.dispose(),ae.dispose(),ae.removeEventListener("sessionstart",xs),ae.removeEventListener("sessionend",sr),Oi.stop()};function me(L){L.preventDefault(),console.log("THREE.WebGLRenderer: Context Lost."),B=!0}function Ue(){console.log("THREE.WebGLRenderer: Context Restored."),B=!1;const L=Dt.autoReset,Y=Be.enabled,ne=Be.autoUpdate,ie=Be.needsUpdate,$=Be.type;Pe(),Dt.autoReset=L,Be.enabled=Y,Be.autoUpdate=ne,Be.needsUpdate=ie,Be.type=$}function Ie(L){console.error("THREE.WebGLRenderer: A WebGL context could not be created. Reason: ",L.statusMessage)}function ct(L){const Y=L.target;Y.removeEventListener("dispose",ct),Ht(Y)}function Ht(L){rn(L),Ze.remove(L)}function rn(L){const Y=Ze.get(L).programs;Y!==void 0&&(Y.forEach(function(ne){Xe.releaseProgram(ne)}),L.isShaderMaterial&&Xe.releaseShaderCache(L))}this.renderBufferDirect=function(L,Y,ne,ie,$,Te){Y===null&&(Y=wt);const Ee=$.isMesh&&$.matrixWorld.determinant()<0,Ye=Aa(L,Y,ne,ie,$);Je.setMaterial(ie,Ee);let Ve=ne.index,rt=1;if(ie.wireframe===!0){if(Ve=_e.getWireframeAttribute(ne),Ve===void 0)return;rt=2}const at=ne.drawRange,$e=ne.attributes.position;let Et=at.start*rt,Nt=(at.start+at.count)*rt;Te!==null&&(Et=Math.max(Et,Te.start*rt),Nt=Math.min(Nt,(Te.start+Te.count)*rt)),Ve!==null?(Et=Math.max(Et,0),Nt=Math.min(Nt,Ve.count)):$e!=null&&(Et=Math.max(Et,0),Nt=Math.min(Nt,$e.count));const Mt=Nt-Et;if(Mt<0||Mt===1/0)return;Pt.setup($,ie,Ye,ne,Ve);let _n,dt=He;if(Ve!==null&&(_n=xe.get(Ve),dt=yt,dt.setIndex(_n)),$.isMesh)ie.wireframe===!0?(Je.setLineWidth(ie.wireframeLinewidth*Lt()),dt.setMode(X.LINES)):dt.setMode(X.TRIANGLES);else if($.isLine){let Ke=ie.linewidth;Ke===void 0&&(Ke=1),Je.setLineWidth(Ke*Lt()),$.isLineSegments?dt.setMode(X.LINES):$.isLineLoop?dt.setMode(X.LINE_LOOP):dt.setMode(X.LINE_STRIP)}else $.isPoints?dt.setMode(X.POINTS):$.isSprite&&dt.setMode(X.TRIANGLES);if($.isBatchedMesh)if($._multiDrawInstances!==null)dt.renderMultiDrawInstances($._multiDrawStarts,$._multiDrawCounts,$._multiDrawCount,$._multiDrawInstances);else if(pt.get("WEBGL_multi_draw"))dt.renderMultiDraw($._multiDrawStarts,$._multiDrawCounts,$._multiDrawCount);else{const Ke=$._multiDrawStarts,di=$._multiDrawCounts,Ct=$._multiDrawCount,yn=Ve?xe.get(Ve).bytesPerElement:1,hi=Ze.get(ie).currentProgram.getUniforms();for(let sn=0;sn<Ct;sn++)hi.setValue(X,"_gl_DrawID",sn),dt.render(Ke[sn]/yn,di[sn])}else if($.isInstancedMesh)dt.renderInstances(Et,Mt,$.count);else if(ne.isInstancedBufferGeometry){const Ke=ne._maxInstanceCount!==void 0?ne._maxInstanceCount:1/0,di=Math.min(ne.instanceCount,Ke);dt.renderInstances(Et,Mt,di)}else dt.render(Et,Mt)};function bt(L,Y,ne){L.transparent===!0&&L.side===Zn&&L.forceSinglePass===!1?(L.side=Gn,L.needsUpdate=!0,vs(L,Y,ne),L.side=kr,L.needsUpdate=!0,vs(L,Y,ne),L.side=Zn):vs(L,Y,ne)}this.compile=function(L,Y,ne=null){ne===null&&(ne=L),p=xt.get(ne),p.init(Y),C.push(p),ne.traverseVisible(function($){$.isLight&&$.layers.test(Y.layers)&&(p.pushLight($),$.castShadow&&p.pushShadow($))}),L!==ne&&L.traverseVisible(function($){$.isLight&&$.layers.test(Y.layers)&&(p.pushLight($),$.castShadow&&p.pushShadow($))}),p.setupLights();const ie=new Set;return L.traverse(function($){if(!($.isMesh||$.isPoints||$.isLine||$.isSprite))return;const Te=$.material;if(Te)if(Array.isArray(Te))for(let Ee=0;Ee<Te.length;Ee++){const Ye=Te[Ee];bt(Ye,ne,$),ie.add(Ye)}else bt(Te,ne,$),ie.add(Te)}),C.pop(),p=null,ie},this.compileAsync=function(L,Y,ne=null){const ie=this.compile(L,Y,ne);return new Promise($=>{function Te(){if(ie.forEach(function(Ee){Ze.get(Ee).currentProgram.isReady()&&ie.delete(Ee)}),ie.size===0){$(L);return}setTimeout(Te,10)}pt.get("KHR_parallel_shader_compile")!==null?Te():setTimeout(Te,10)})};let Un=null;function Cn(L){Un&&Un(L)}function xs(){Oi.stop()}function sr(){Oi.start()}const Oi=new Yg;Oi.setAnimationLoop(Cn),typeof self<"u"&&Oi.setContext(self),this.setAnimationLoop=function(L){Un=L,ae.setAnimationLoop(L),L===null?Oi.stop():Oi.start()},ae.addEventListener("sessionstart",xs),ae.addEventListener("sessionend",sr),this.render=function(L,Y){if(Y!==void 0&&Y.isCamera!==!0){console.error("THREE.WebGLRenderer.render: camera is not an instance of THREE.Camera.");return}if(B===!0)return;if(L.matrixWorldAutoUpdate===!0&&L.updateMatrixWorld(),Y.parent===null&&Y.matrixWorldAutoUpdate===!0&&Y.updateMatrixWorld(),ae.enabled===!0&&ae.isPresenting===!0&&(ae.cameraAutoUpdate===!0&&ae.updateCamera(Y),Y=ae.getCamera()),L.isScene===!0&&L.onBeforeRender(T,L,Y,U),p=xt.get(L,C.length),p.init(Y),C.push(p),Ae.multiplyMatrices(Y.projectionMatrix,Y.matrixWorldInverse),Z.setFromProjectionMatrix(Ae),ge=this.localClippingEnabled,ce=Me.init(this.clippingPlanes,ge),S=Fe.get(L,N.length),S.init(),N.push(S),ae.enabled===!0&&ae.isPresenting===!0){const Te=T.xr.getDepthSensingMesh();Te!==null&&ki(Te,Y,-1/0,T.sortObjects)}ki(L,Y,0,T.sortObjects),S.finish(),T.sortObjects===!0&&S.sort(de,oe),gt=ae.enabled===!1||ae.isPresenting===!1||ae.hasDepthSensing()===!1,gt&&tt.addToRenderList(S,L),this.info.render.frame++,ce===!0&&Me.beginShadows();const ne=p.state.shadowsArray;Be.render(ne,L,Y),ce===!0&&Me.endShadows(),this.info.autoReset===!0&&this.info.reset();const ie=S.opaque,$=S.transmissive;if(p.setupLights(),Y.isArrayCamera){const Te=Y.cameras;if($.length>0)for(let Ee=0,Ye=Te.length;Ee<Ye;Ee++){const Ve=Te[Ee];Br(ie,$,L,Ve)}gt&&tt.render(L);for(let Ee=0,Ye=Te.length;Ee<Ye;Ee++){const Ve=Te[Ee];zr(S,L,Ve,Ve.viewport)}}else $.length>0&&Br(ie,$,L,Y),gt&&tt.render(L),zr(S,L,Y);U!==null&&(D.updateMultisampleRenderTarget(U),D.updateRenderTargetMipmap(U)),L.isScene===!0&&L.onAfterRender(T,L,Y),Pt.resetDefaultState(),P=-1,b=null,C.pop(),C.length>0?(p=C[C.length-1],ce===!0&&Me.setGlobalState(T.clippingPlanes,p.state.camera)):p=null,N.pop(),N.length>0?S=N[N.length-1]:S=null};function ki(L,Y,ne,ie){if(L.visible===!1)return;if(L.layers.test(Y.layers)){if(L.isGroup)ne=L.renderOrder;else if(L.isLOD)L.autoUpdate===!0&&L.update(Y);else if(L.isLight)p.pushLight(L),L.castShadow&&p.pushShadow(L);else if(L.isSprite){if(!L.frustumCulled||Z.intersectsSprite(L)){ie&&We.setFromMatrixPosition(L.matrixWorld).applyMatrix4(Ae);const Ee=pe.update(L),Ye=L.material;Ye.visible&&S.push(L,Ee,Ye,ne,We.z,null)}}else if((L.isMesh||L.isLine||L.isPoints)&&(!L.frustumCulled||Z.intersectsObject(L))){const Ee=pe.update(L),Ye=L.material;if(ie&&(L.boundingSphere!==void 0?(L.boundingSphere===null&&L.computeBoundingSphere(),We.copy(L.boundingSphere.center)):(Ee.boundingSphere===null&&Ee.computeBoundingSphere(),We.copy(Ee.boundingSphere.center)),We.applyMatrix4(L.matrixWorld).applyMatrix4(Ae)),Array.isArray(Ye)){const Ve=Ee.groups;for(let rt=0,at=Ve.length;rt<at;rt++){const $e=Ve[rt],Et=Ye[$e.materialIndex];Et&&Et.visible&&S.push(L,Ee,Et,ne,We.z,$e)}}else Ye.visible&&S.push(L,Ee,Ye,ne,We.z,null)}}const Te=L.children;for(let Ee=0,Ye=Te.length;Ee<Ye;Ee++)ki(Te[Ee],Y,ne,ie)}function zr(L,Y,ne,ie){const $=L.opaque,Te=L.transmissive,Ee=L.transparent;p.setupLightsView(ne),ce===!0&&Me.setGlobalState(T.clippingPlanes,ne),ie&&Je.viewport(z.copy(ie)),$.length>0&&or($,Y,ne),Te.length>0&&or(Te,Y,ne),Ee.length>0&&or(Ee,Y,ne),Je.buffers.depth.setTest(!0),Je.buffers.depth.setMask(!0),Je.buffers.color.setMask(!0),Je.setPolygonOffset(!1)}function Br(L,Y,ne,ie){if((ne.isScene===!0?ne.overrideMaterial:null)!==null)return;p.state.transmissionRenderTarget[ie.id]===void 0&&(p.state.transmissionRenderTarget[ie.id]=new ds(1,1,{generateMipmaps:!0,type:pt.has("EXT_color_buffer_half_float")||pt.has("EXT_color_buffer_float")?Ea:rr,minFilter:cs,samples:4,stencilBuffer:l,resolveDepthBuffer:!1,resolveStencilBuffer:!1,colorSpace:At.workingColorSpace}));const Te=p.state.transmissionRenderTarget[ie.id],Ee=ie.viewport||z;Te.setSize(Ee.z,Ee.w);const Ye=T.getRenderTarget();T.setRenderTarget(Te),T.getClearColor(le),he=T.getClearAlpha(),he<1&&T.setClearColor(16777215,.5),T.clear(),gt&&tt.render(ne);const Ve=T.toneMapping;T.toneMapping=Ur;const rt=ie.viewport;if(ie.viewport!==void 0&&(ie.viewport=void 0),p.setupLightsView(ie),ce===!0&&Me.setGlobalState(T.clippingPlanes,ie),or(L,ne,ie),D.updateMultisampleRenderTarget(Te),D.updateRenderTargetMipmap(Te),pt.has("WEBGL_multisampled_render_to_texture")===!1){let at=!1;for(let $e=0,Et=Y.length;$e<Et;$e++){const Nt=Y[$e],Mt=Nt.object,_n=Nt.geometry,dt=Nt.material,Ke=Nt.group;if(dt.side===Zn&&Mt.layers.test(ie.layers)){const di=dt.side;dt.side=Gn,dt.needsUpdate=!0,ba(Mt,ne,ie,_n,dt,Ke),dt.side=di,dt.needsUpdate=!0,at=!0}}at===!0&&(D.updateMultisampleRenderTarget(Te),D.updateRenderTargetMipmap(Te))}T.setRenderTarget(Ye),T.setClearColor(le,he),rt!==void 0&&(ie.viewport=rt),T.toneMapping=Ve}function or(L,Y,ne){const ie=Y.isScene===!0?Y.overrideMaterial:null;for(let $=0,Te=L.length;$<Te;$++){const Ee=L[$],Ye=Ee.object,Ve=Ee.geometry,rt=ie===null?Ee.material:ie,at=Ee.group;Ye.layers.test(ne.layers)&&ba(Ye,Y,ne,Ve,rt,at)}}function ba(L,Y,ne,ie,$,Te){L.onBeforeRender(T,Y,ne,ie,$,Te),L.modelViewMatrix.multiplyMatrices(ne.matrixWorldInverse,L.matrixWorld),L.normalMatrix.getNormalMatrix(L.modelViewMatrix),$.onBeforeRender(T,Y,ne,ie,L,Te),$.transparent===!0&&$.side===Zn&&$.forceSinglePass===!1?($.side=Gn,$.needsUpdate=!0,T.renderBufferDirect(ne,Y,ie,$,L,Te),$.side=kr,$.needsUpdate=!0,T.renderBufferDirect(ne,Y,ie,$,L,Te),$.side=Zn):T.renderBufferDirect(ne,Y,ie,$,L,Te),L.onAfterRender(T,Y,ne,ie,$,Te)}function vs(L,Y,ne){Y.isScene!==!0&&(Y=wt);const ie=Ze.get(L),$=p.state.lights,Te=p.state.shadowsArray,Ee=$.state.version,Ye=Xe.getParameters(L,$.state,Te,Y,ne),Ve=Xe.getProgramCacheKey(Ye);let rt=ie.programs;ie.environment=L.isMeshStandardMaterial?Y.environment:null,ie.fog=Y.fog,ie.envMap=(L.isMeshStandardMaterial?Q:R).get(L.envMap||ie.environment),ie.envMapRotation=ie.environment!==null&&L.envMap===null?Y.environmentRotation:L.envMapRotation,rt===void 0&&(L.addEventListener("dispose",ct),rt=new Map,ie.programs=rt);let at=rt.get(Ve);if(at!==void 0){if(ie.currentProgram===at&&ie.lightsStateVersion===Ee)return bi(L,Ye),at}else Ye.uniforms=Xe.getUniforms(L),L.onBeforeCompile(Ye,T),at=Xe.acquireProgram(Ye,Ve),rt.set(Ve,at),ie.uniforms=Ye.uniforms;const $e=ie.uniforms;return(!L.isShaderMaterial&&!L.isRawShaderMaterial||L.clipping===!0)&&($e.clippingPlanes=Me.uniform),bi(L,Ye),ie.needsLights=Nc(L),ie.lightsStateVersion=Ee,ie.needsLights&&($e.ambientLightColor.value=$.state.ambient,$e.lightProbe.value=$.state.probe,$e.directionalLights.value=$.state.directional,$e.directionalLightShadows.value=$.state.directionalShadow,$e.spotLights.value=$.state.spot,$e.spotLightShadows.value=$.state.spotShadow,$e.rectAreaLights.value=$.state.rectArea,$e.ltc_1.value=$.state.rectAreaLTC1,$e.ltc_2.value=$.state.rectAreaLTC2,$e.pointLights.value=$.state.point,$e.pointLightShadows.value=$.state.pointShadow,$e.hemisphereLights.value=$.state.hemi,$e.directionalShadowMap.value=$.state.directionalShadowMap,$e.directionalShadowMatrix.value=$.state.directionalShadowMatrix,$e.spotShadowMap.value=$.state.spotShadowMap,$e.spotLightMatrix.value=$.state.spotLightMatrix,$e.spotLightMap.value=$.state.spotLightMap,$e.pointShadowMap.value=$.state.pointShadowMap,$e.pointShadowMatrix.value=$.state.pointShadowMatrix),ie.currentProgram=at,ie.uniformsList=null,at}function Ta(L){if(L.uniformsList===null){const Y=L.currentProgram.getUniforms();L.uniformsList=fc.seqWithValue(Y.seq,L.uniforms)}return L.uniformsList}function bi(L,Y){const ne=Ze.get(L);ne.outputColorSpace=Y.outputColorSpace,ne.batching=Y.batching,ne.batchingColor=Y.batchingColor,ne.instancing=Y.instancing,ne.instancingColor=Y.instancingColor,ne.instancingMorph=Y.instancingMorph,ne.skinning=Y.skinning,ne.morphTargets=Y.morphTargets,ne.morphNormals=Y.morphNormals,ne.morphColors=Y.morphColors,ne.morphTargetsCount=Y.morphTargetsCount,ne.numClippingPlanes=Y.numClippingPlanes,ne.numIntersection=Y.numClipIntersection,ne.vertexAlphas=Y.vertexAlphas,ne.vertexTangents=Y.vertexTangents,ne.toneMapping=Y.toneMapping}function Aa(L,Y,ne,ie,$){Y.isScene!==!0&&(Y=wt),D.resetTextureUnits();const Te=Y.fog,Ee=ie.isMeshStandardMaterial?Y.environment:null,Ye=U===null?T.outputColorSpace:U.isXRRenderTarget===!0?U.texture.colorSpace:yo,Ve=(ie.isMeshStandardMaterial?Q:R).get(ie.envMap||Ee),rt=ie.vertexColors===!0&&!!ne.attributes.color&&ne.attributes.color.itemSize===4,at=!!ne.attributes.tangent&&(!!ie.normalMap||ie.anisotropy>0),$e=!!ne.morphAttributes.position,Et=!!ne.morphAttributes.normal,Nt=!!ne.morphAttributes.color;let Mt=Ur;ie.toneMapped&&(U===null||U.isXRRenderTarget===!0)&&(Mt=T.toneMapping);const _n=ne.morphAttributes.position||ne.morphAttributes.normal||ne.morphAttributes.color,dt=_n!==void 0?_n.length:0,Ke=Ze.get(ie),di=p.state.lights;if(ce===!0&&(ge===!0||L!==b)){const Rn=L===b&&ie.id===P;Me.setState(ie,L,Rn)}let Ct=!1;ie.version===Ke.__version?(Ke.needsLights&&Ke.lightsStateVersion!==di.state.version||Ke.outputColorSpace!==Ye||$.isBatchedMesh&&Ke.batching===!1||!$.isBatchedMesh&&Ke.batching===!0||$.isBatchedMesh&&Ke.batchingColor===!0&&$.colorTexture===null||$.isBatchedMesh&&Ke.batchingColor===!1&&$.colorTexture!==null||$.isInstancedMesh&&Ke.instancing===!1||!$.isInstancedMesh&&Ke.instancing===!0||$.isSkinnedMesh&&Ke.skinning===!1||!$.isSkinnedMesh&&Ke.skinning===!0||$.isInstancedMesh&&Ke.instancingColor===!0&&$.instanceColor===null||$.isInstancedMesh&&Ke.instancingColor===!1&&$.instanceColor!==null||$.isInstancedMesh&&Ke.instancingMorph===!0&&$.morphTexture===null||$.isInstancedMesh&&Ke.instancingMorph===!1&&$.morphTexture!==null||Ke.envMap!==Ve||ie.fog===!0&&Ke.fog!==Te||Ke.numClippingPlanes!==void 0&&(Ke.numClippingPlanes!==Me.numPlanes||Ke.numIntersection!==Me.numIntersection)||Ke.vertexAlphas!==rt||Ke.vertexTangents!==at||Ke.morphTargets!==$e||Ke.morphNormals!==Et||Ke.morphColors!==Nt||Ke.toneMapping!==Mt||Ke.morphTargetsCount!==dt)&&(Ct=!0):(Ct=!0,Ke.__version=ie.version);let yn=Ke.currentProgram;Ct===!0&&(yn=vs(ie,Y,$));let hi=!1,sn=!1,Ti=!1;const Ft=yn.getUniforms(),Jn=Ke.uniforms;if(Je.useProgram(yn.program)&&(hi=!0,sn=!0,Ti=!0),ie.id!==P&&(P=ie.id,sn=!0),hi||b!==L){Je.buffers.depth.getReversed()?(fe.copy(L.projectionMatrix),jy(fe),Vy(fe),Ft.setValue(X,"projectionMatrix",fe)):Ft.setValue(X,"projectionMatrix",L.projectionMatrix),Ft.setValue(X,"viewMatrix",L.matrixWorldInverse);const Qn=Ft.map.cameraPosition;Qn!==void 0&&Qn.setValue(X,be.setFromMatrixPosition(L.matrixWorld)),ht.logarithmicDepthBuffer&&Ft.setValue(X,"logDepthBufFC",2/(Math.log(L.far+1)/Math.LN2)),(ie.isMeshPhongMaterial||ie.isMeshToonMaterial||ie.isMeshLambertMaterial||ie.isMeshBasicMaterial||ie.isMeshStandardMaterial||ie.isShaderMaterial)&&Ft.setValue(X,"isOrthographic",L.isOrthographicCamera===!0),b!==L&&(b=L,sn=!0,Ti=!0)}if($.isSkinnedMesh){Ft.setOptional(X,$,"bindMatrix"),Ft.setOptional(X,$,"bindMatrixInverse");const Rn=$.skeleton;Rn&&(Rn.boneTexture===null&&Rn.computeBoneTexture(),Ft.setValue(X,"boneTexture",Rn.boneTexture,D))}$.isBatchedMesh&&(Ft.setOptional(X,$,"batchingTexture"),Ft.setValue(X,"batchingTexture",$._matricesTexture,D),Ft.setOptional(X,$,"batchingIdTexture"),Ft.setValue(X,"batchingIdTexture",$._indirectTexture,D),Ft.setOptional(X,$,"batchingColorTexture"),$._colorsTexture!==null&&Ft.setValue(X,"batchingColorTexture",$._colorsTexture,D));const Fi=ne.morphAttributes;if((Fi.position!==void 0||Fi.normal!==void 0||Fi.color!==void 0)&&it.update($,ne,yn),(sn||Ke.receiveShadow!==$.receiveShadow)&&(Ke.receiveShadow=$.receiveShadow,Ft.setValue(X,"receiveShadow",$.receiveShadow)),ie.isMeshGouraudMaterial&&ie.envMap!==null&&(Jn.envMap.value=Ve,Jn.flipEnvMap.value=Ve.isCubeTexture&&Ve.isRenderTargetTexture===!1?-1:1),ie.isMeshStandardMaterial&&ie.envMap===null&&Y.environment!==null&&(Jn.envMapIntensity.value=Y.environmentIntensity),sn&&(Ft.setValue(X,"toneMappingExposure",T.toneMappingExposure),Ke.needsLights&&Ca(Jn,Ti),Te&&ie.fog===!0&&Ne.refreshFogUniforms(Jn,Te),Ne.refreshMaterialUniforms(Jn,ie,j,ue,p.state.transmissionRenderTarget[L.id]),fc.upload(X,Ta(Ke),Jn,D)),ie.isShaderMaterial&&ie.uniformsNeedUpdate===!0&&(fc.upload(X,Ta(Ke),Jn,D),ie.uniformsNeedUpdate=!1),ie.isSpriteMaterial&&Ft.setValue(X,"center",$.center),Ft.setValue(X,"modelViewMatrix",$.modelViewMatrix),Ft.setValue(X,"normalMatrix",$.normalMatrix),Ft.setValue(X,"modelMatrix",$.matrixWorld),ie.isShaderMaterial||ie.isRawShaderMaterial){const Rn=ie.uniformsGroups;for(let Qn=0,On=Rn.length;Qn<On;Qn++){const Ra=Rn[Qn];W.update(Ra,yn),W.bind(Ra,yn)}}return yn}function Ca(L,Y){L.ambientLightColor.needsUpdate=Y,L.lightProbe.needsUpdate=Y,L.directionalLights.needsUpdate=Y,L.directionalLightShadows.needsUpdate=Y,L.pointLights.needsUpdate=Y,L.pointLightShadows.needsUpdate=Y,L.spotLights.needsUpdate=Y,L.spotLightShadows.needsUpdate=Y,L.rectAreaLights.needsUpdate=Y,L.hemisphereLights.needsUpdate=Y}function Nc(L){return L.isMeshLambertMaterial||L.isMeshToonMaterial||L.isMeshPhongMaterial||L.isMeshStandardMaterial||L.isShadowMaterial||L.isShaderMaterial&&L.lights===!0}this.getActiveCubeFace=function(){return O},this.getActiveMipmapLevel=function(){return I},this.getRenderTarget=function(){return U},this.setRenderTargetTextures=function(L,Y,ne){Ze.get(L.texture).__webglTexture=Y,Ze.get(L.depthTexture).__webglTexture=ne;const ie=Ze.get(L);ie.__hasExternalTextures=!0,ie.__autoAllocateDepthBuffer=ne===void 0,ie.__autoAllocateDepthBuffer||pt.has("WEBGL_multisampled_render_to_texture")===!0&&(console.warn("THREE.WebGLRenderer: Render-to-texture extension was disabled because an external texture was provided"),ie.__useRenderToTexture=!1)},this.setRenderTargetFramebuffer=function(L,Y){const ne=Ze.get(L);ne.__webglFramebuffer=Y,ne.__useDefaultFramebuffer=Y===void 0},this.setRenderTarget=function(L,Y=0,ne=0){U=L,O=Y,I=ne;let ie=!0,$=null,Te=!1,Ee=!1;if(L){const Ve=Ze.get(L);if(Ve.__useDefaultFramebuffer!==void 0)Je.bindFramebuffer(X.FRAMEBUFFER,null),ie=!1;else if(Ve.__webglFramebuffer===void 0)D.setupRenderTarget(L);else if(Ve.__hasExternalTextures)D.rebindTextures(L,Ze.get(L.texture).__webglTexture,Ze.get(L.depthTexture).__webglTexture);else if(L.depthBuffer){const $e=L.depthTexture;if(Ve.__boundDepthTexture!==$e){if($e!==null&&Ze.has($e)&&(L.width!==$e.image.width||L.height!==$e.image.height))throw new Error("WebGLRenderTarget: Attached DepthTexture is initialized to the incorrect size.");D.setupDepthRenderbuffer(L)}}const rt=L.texture;(rt.isData3DTexture||rt.isDataArrayTexture||rt.isCompressedArrayTexture)&&(Ee=!0);const at=Ze.get(L).__webglFramebuffer;L.isWebGLCubeRenderTarget?(Array.isArray(at[Y])?$=at[Y][ne]:$=at[Y],Te=!0):L.samples>0&&D.useMultisampledRTT(L)===!1?$=Ze.get(L).__webglMultisampledFramebuffer:Array.isArray(at)?$=at[ne]:$=at,z.copy(L.viewport),ee.copy(L.scissor),q=L.scissorTest}else z.copy(F).multiplyScalar(j).floor(),ee.copy(re).multiplyScalar(j).floor(),q=Re;if(Je.bindFramebuffer(X.FRAMEBUFFER,$)&&ie&&Je.drawBuffers(L,$),Je.viewport(z),Je.scissor(ee),Je.setScissorTest(q),Te){const Ve=Ze.get(L.texture);X.framebufferTexture2D(X.FRAMEBUFFER,X.COLOR_ATTACHMENT0,X.TEXTURE_CUBE_MAP_POSITIVE_X+Y,Ve.__webglTexture,ne)}else if(Ee){const Ve=Ze.get(L.texture),rt=Y||0;X.framebufferTextureLayer(X.FRAMEBUFFER,X.COLOR_ATTACHMENT0,Ve.__webglTexture,ne||0,rt)}P=-1},this.readRenderTargetPixels=function(L,Y,ne,ie,$,Te,Ee){if(!(L&&L.isWebGLRenderTarget)){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");return}let Ye=Ze.get(L).__webglFramebuffer;if(L.isWebGLCubeRenderTarget&&Ee!==void 0&&(Ye=Ye[Ee]),Ye){Je.bindFramebuffer(X.FRAMEBUFFER,Ye);try{const Ve=L.texture,rt=Ve.format,at=Ve.type;if(!ht.textureFormatReadable(rt)){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.");return}if(!ht.textureTypeReadable(at)){console.error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.");return}Y>=0&&Y<=L.width-ie&&ne>=0&&ne<=L.height-$&&X.readPixels(Y,ne,ie,$,lt.convert(rt),lt.convert(at),Te)}finally{const Ve=U!==null?Ze.get(U).__webglFramebuffer:null;Je.bindFramebuffer(X.FRAMEBUFFER,Ve)}}},this.readRenderTargetPixelsAsync=async function(L,Y,ne,ie,$,Te,Ee){if(!(L&&L.isWebGLRenderTarget))throw new Error("THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.");let Ye=Ze.get(L).__webglFramebuffer;if(L.isWebGLCubeRenderTarget&&Ee!==void 0&&(Ye=Ye[Ee]),Ye){const Ve=L.texture,rt=Ve.format,at=Ve.type;if(!ht.textureFormatReadable(rt))throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in RGBA or implementation defined format.");if(!ht.textureTypeReadable(at))throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in UnsignedByteType or implementation defined type.");if(Y>=0&&Y<=L.width-ie&&ne>=0&&ne<=L.height-$){Je.bindFramebuffer(X.FRAMEBUFFER,Ye);const $e=X.createBuffer();X.bindBuffer(X.PIXEL_PACK_BUFFER,$e),X.bufferData(X.PIXEL_PACK_BUFFER,Te.byteLength,X.STREAM_READ),X.readPixels(Y,ne,ie,$,lt.convert(rt),lt.convert(at),0);const Et=U!==null?Ze.get(U).__webglFramebuffer:null;Je.bindFramebuffer(X.FRAMEBUFFER,Et);const Nt=X.fenceSync(X.SYNC_GPU_COMMANDS_COMPLETE,0);return X.flush(),await Hy(X,Nt,4),X.bindBuffer(X.PIXEL_PACK_BUFFER,$e),X.getBufferSubData(X.PIXEL_PACK_BUFFER,0,Te),X.deleteBuffer($e),X.deleteSync(Nt),Te}else throw new Error("THREE.WebGLRenderer.readRenderTargetPixelsAsync: requested read bounds are out of range.")}},this.copyFramebufferToTexture=function(L,Y=null,ne=0){L.isTexture!==!0&&(la("WebGLRenderer: copyFramebufferToTexture function signature has changed."),Y=arguments[0]||null,L=arguments[1]);const ie=Math.pow(2,-ne),$=Math.floor(L.image.width*ie),Te=Math.floor(L.image.height*ie),Ee=Y!==null?Y.x:0,Ye=Y!==null?Y.y:0;D.setTexture2D(L,0),X.copyTexSubImage2D(X.TEXTURE_2D,ne,0,0,Ee,Ye,$,Te),Je.unbindTexture()},this.copyTextureToTexture=function(L,Y,ne=null,ie=null,$=0){L.isTexture!==!0&&(la("WebGLRenderer: copyTextureToTexture function signature has changed."),ie=arguments[0]||null,L=arguments[1],Y=arguments[2],$=arguments[3]||0,ne=null);let Te,Ee,Ye,Ve,rt,at,$e,Et,Nt;const Mt=L.isCompressedTexture?L.mipmaps[$]:L.image;ne!==null?(Te=ne.max.x-ne.min.x,Ee=ne.max.y-ne.min.y,Ye=ne.isBox3?ne.max.z-ne.min.z:1,Ve=ne.min.x,rt=ne.min.y,at=ne.isBox3?ne.min.z:0):(Te=Mt.width,Ee=Mt.height,Ye=Mt.depth||1,Ve=0,rt=0,at=0),ie!==null?($e=ie.x,Et=ie.y,Nt=ie.z):($e=0,Et=0,Nt=0);const _n=lt.convert(Y.format),dt=lt.convert(Y.type);let Ke;Y.isData3DTexture?(D.setTexture3D(Y,0),Ke=X.TEXTURE_3D):Y.isDataArrayTexture||Y.isCompressedArrayTexture?(D.setTexture2DArray(Y,0),Ke=X.TEXTURE_2D_ARRAY):(D.setTexture2D(Y,0),Ke=X.TEXTURE_2D),X.pixelStorei(X.UNPACK_FLIP_Y_WEBGL,Y.flipY),X.pixelStorei(X.UNPACK_PREMULTIPLY_ALPHA_WEBGL,Y.premultiplyAlpha),X.pixelStorei(X.UNPACK_ALIGNMENT,Y.unpackAlignment);const di=X.getParameter(X.UNPACK_ROW_LENGTH),Ct=X.getParameter(X.UNPACK_IMAGE_HEIGHT),yn=X.getParameter(X.UNPACK_SKIP_PIXELS),hi=X.getParameter(X.UNPACK_SKIP_ROWS),sn=X.getParameter(X.UNPACK_SKIP_IMAGES);X.pixelStorei(X.UNPACK_ROW_LENGTH,Mt.width),X.pixelStorei(X.UNPACK_IMAGE_HEIGHT,Mt.height),X.pixelStorei(X.UNPACK_SKIP_PIXELS,Ve),X.pixelStorei(X.UNPACK_SKIP_ROWS,rt),X.pixelStorei(X.UNPACK_SKIP_IMAGES,at);const Ti=L.isDataArrayTexture||L.isData3DTexture,Ft=Y.isDataArrayTexture||Y.isData3DTexture;if(L.isRenderTargetTexture||L.isDepthTexture){const Jn=Ze.get(L),Fi=Ze.get(Y),Rn=Ze.get(Jn.__renderTarget),Qn=Ze.get(Fi.__renderTarget);Je.bindFramebuffer(X.READ_FRAMEBUFFER,Rn.__webglFramebuffer),Je.bindFramebuffer(X.DRAW_FRAMEBUFFER,Qn.__webglFramebuffer);for(let On=0;On<Ye;On++)Ti&&X.framebufferTextureLayer(X.READ_FRAMEBUFFER,X.COLOR_ATTACHMENT0,Ze.get(L).__webglTexture,$,at+On),L.isDepthTexture?(Ft&&X.framebufferTextureLayer(X.DRAW_FRAMEBUFFER,X.COLOR_ATTACHMENT0,Ze.get(Y).__webglTexture,$,Nt+On),X.blitFramebuffer(Ve,rt,Te,Ee,$e,Et,Te,Ee,X.DEPTH_BUFFER_BIT,X.NEAREST)):Ft?X.copyTexSubImage3D(Ke,$,$e,Et,Nt+On,Ve,rt,Te,Ee):X.copyTexSubImage2D(Ke,$,$e,Et,Nt+On,Ve,rt,Te,Ee);Je.bindFramebuffer(X.READ_FRAMEBUFFER,null),Je.bindFramebuffer(X.DRAW_FRAMEBUFFER,null)}else Ft?L.isDataTexture||L.isData3DTexture?X.texSubImage3D(Ke,$,$e,Et,Nt,Te,Ee,Ye,_n,dt,Mt.data):Y.isCompressedArrayTexture?X.compressedTexSubImage3D(Ke,$,$e,Et,Nt,Te,Ee,Ye,_n,Mt.data):X.texSubImage3D(Ke,$,$e,Et,Nt,Te,Ee,Ye,_n,dt,Mt):L.isDataTexture?X.texSubImage2D(X.TEXTURE_2D,$,$e,Et,Te,Ee,_n,dt,Mt.data):L.isCompressedTexture?X.compressedTexSubImage2D(X.TEXTURE_2D,$,$e,Et,Mt.width,Mt.height,_n,Mt.data):X.texSubImage2D(X.TEXTURE_2D,$,$e,Et,Te,Ee,_n,dt,Mt);X.pixelStorei(X.UNPACK_ROW_LENGTH,di),X.pixelStorei(X.UNPACK_IMAGE_HEIGHT,Ct),X.pixelStorei(X.UNPACK_SKIP_PIXELS,yn),X.pixelStorei(X.UNPACK_SKIP_ROWS,hi),X.pixelStorei(X.UNPACK_SKIP_IMAGES,sn),$===0&&Y.generateMipmaps&&X.generateMipmap(Ke),Je.unbindTexture()},this.copyTextureToTexture3D=function(L,Y,ne=null,ie=null,$=0){return L.isTexture!==!0&&(la("WebGLRenderer: copyTextureToTexture3D function signature has changed."),ne=arguments[0]||null,ie=arguments[1]||null,L=arguments[2],Y=arguments[3],$=arguments[4]||0),la('WebGLRenderer: copyTextureToTexture3D function has been deprecated. Use "copyTextureToTexture" instead.'),this.copyTextureToTexture(L,Y,ne,ie,$)},this.initRenderTarget=function(L){Ze.get(L).__webglFramebuffer===void 0&&D.setupRenderTarget(L)},this.initTexture=function(L){L.isCubeTexture?D.setTextureCube(L,0):L.isData3DTexture?D.setTexture3D(L,0):L.isDataArrayTexture||L.isCompressedArrayTexture?D.setTexture2DArray(L,0):D.setTexture2D(L,0),Je.unbindTexture()},this.resetState=function(){O=0,I=0,U=null,Je.reset(),Pt.reset()},typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}get coordinateSystem(){return tr}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(e){this._outputColorSpace=e;const t=this.getContext();t.drawingBufferColorspace=At._getDrawingBufferColorSpace(e),t.unpackColorSpace=At._getUnpackColorSpace()}}class rf{constructor(e,t=25e-5){this.isFogExp2=!0,this.name="",this.color=new _t(e),this.density=t}clone(){return new rf(this.color,this.density)}toJSON(){return{type:"FogExp2",name:this.name,color:this.color.getHex(),density:this.density}}}class Qw extends cn{constructor(){super(),this.isScene=!0,this.type="Scene",this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.backgroundRotation=new Ii,this.environmentIntensity=1,this.environmentRotation=new Ii,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("observe",{detail:this}))}copy(e,t){return super.copy(e,t),e.background!==null&&(this.background=e.background.clone()),e.environment!==null&&(this.environment=e.environment.clone()),e.fog!==null&&(this.fog=e.fog.clone()),this.backgroundBlurriness=e.backgroundBlurriness,this.backgroundIntensity=e.backgroundIntensity,this.backgroundRotation.copy(e.backgroundRotation),this.environmentIntensity=e.environmentIntensity,this.environmentRotation.copy(e.environmentRotation),e.overrideMaterial!==null&&(this.overrideMaterial=e.overrideMaterial.clone()),this.matrixAutoUpdate=e.matrixAutoUpdate,this}toJSON(e){const t=super.toJSON(e);return this.fog!==null&&(t.object.fog=this.fog.toJSON()),this.backgroundBlurriness>0&&(t.object.backgroundBlurriness=this.backgroundBlurriness),this.backgroundIntensity!==1&&(t.object.backgroundIntensity=this.backgroundIntensity),t.object.backgroundRotation=this.backgroundRotation.toArray(),this.environmentIntensity!==1&&(t.object.environmentIntensity=this.environmentIntensity),t.object.environmentRotation=this.environmentRotation.toArray(),t}}class eb{constructor(e,t){this.isInterleavedBuffer=!0,this.array=e,this.stride=t,this.count=e!==void 0?e.length/t:0,this.usage=Uh,this.updateRanges=[],this.version=0,this.uuid=nr()}onUploadCallback(){}set needsUpdate(e){e===!0&&this.version++}setUsage(e){return this.usage=e,this}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}copy(e){return this.array=new e.array.constructor(e.array),this.count=e.count,this.stride=e.stride,this.usage=e.usage,this}copyAt(e,t,r){e*=this.stride,r*=t.stride;for(let o=0,l=this.stride;o<l;o++)this.array[e+o]=t.array[r+o];return this}set(e,t=0){return this.array.set(e,t),this}clone(e){e.arrayBuffers===void 0&&(e.arrayBuffers={}),this.array.buffer._uuid===void 0&&(this.array.buffer._uuid=nr()),e.arrayBuffers[this.array.buffer._uuid]===void 0&&(e.arrayBuffers[this.array.buffer._uuid]=this.array.slice(0).buffer);const t=new this.array.constructor(e.arrayBuffers[this.array.buffer._uuid]),r=new this.constructor(t,this.stride);return r.setUsage(this.usage),r}onUpload(e){return this.onUploadCallback=e,this}toJSON(e){return e.arrayBuffers===void 0&&(e.arrayBuffers={}),this.array.buffer._uuid===void 0&&(this.array.buffer._uuid=nr()),e.arrayBuffers[this.array.buffer._uuid]===void 0&&(e.arrayBuffers[this.array.buffer._uuid]=Array.from(new Uint32Array(this.array.buffer))),{uuid:this.uuid,buffer:this.array.buffer._uuid,type:this.array.constructor.name,stride:this.stride}}}const Ln=new V;class _c{constructor(e,t,r,o=!1){this.isInterleavedBufferAttribute=!0,this.name="",this.data=e,this.itemSize=t,this.offset=r,this.normalized=o}get count(){return this.data.count}get array(){return this.data.array}set needsUpdate(e){this.data.needsUpdate=e}applyMatrix4(e){for(let t=0,r=this.data.count;t<r;t++)Ln.fromBufferAttribute(this,t),Ln.applyMatrix4(e),this.setXYZ(t,Ln.x,Ln.y,Ln.z);return this}applyNormalMatrix(e){for(let t=0,r=this.count;t<r;t++)Ln.fromBufferAttribute(this,t),Ln.applyNormalMatrix(e),this.setXYZ(t,Ln.x,Ln.y,Ln.z);return this}transformDirection(e){for(let t=0,r=this.count;t<r;t++)Ln.fromBufferAttribute(this,t),Ln.transformDirection(e),this.setXYZ(t,Ln.x,Ln.y,Ln.z);return this}getComponent(e,t){let r=this.array[e*this.data.stride+this.offset+t];return this.normalized&&(r=Li(r,this.array)),r}setComponent(e,t,r){return this.normalized&&(r=Ot(r,this.array)),this.data.array[e*this.data.stride+this.offset+t]=r,this}setX(e,t){return this.normalized&&(t=Ot(t,this.array)),this.data.array[e*this.data.stride+this.offset]=t,this}setY(e,t){return this.normalized&&(t=Ot(t,this.array)),this.data.array[e*this.data.stride+this.offset+1]=t,this}setZ(e,t){return this.normalized&&(t=Ot(t,this.array)),this.data.array[e*this.data.stride+this.offset+2]=t,this}setW(e,t){return this.normalized&&(t=Ot(t,this.array)),this.data.array[e*this.data.stride+this.offset+3]=t,this}getX(e){let t=this.data.array[e*this.data.stride+this.offset];return this.normalized&&(t=Li(t,this.array)),t}getY(e){let t=this.data.array[e*this.data.stride+this.offset+1];return this.normalized&&(t=Li(t,this.array)),t}getZ(e){let t=this.data.array[e*this.data.stride+this.offset+2];return this.normalized&&(t=Li(t,this.array)),t}getW(e){let t=this.data.array[e*this.data.stride+this.offset+3];return this.normalized&&(t=Li(t,this.array)),t}setXY(e,t,r){return e=e*this.data.stride+this.offset,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array)),this.data.array[e+0]=t,this.data.array[e+1]=r,this}setXYZ(e,t,r,o){return e=e*this.data.stride+this.offset,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array),o=Ot(o,this.array)),this.data.array[e+0]=t,this.data.array[e+1]=r,this.data.array[e+2]=o,this}setXYZW(e,t,r,o,l){return e=e*this.data.stride+this.offset,this.normalized&&(t=Ot(t,this.array),r=Ot(r,this.array),o=Ot(o,this.array),l=Ot(l,this.array)),this.data.array[e+0]=t,this.data.array[e+1]=r,this.data.array[e+2]=o,this.data.array[e+3]=l,this}clone(e){if(e===void 0){console.log("THREE.InterleavedBufferAttribute.clone(): Cloning an interleaved buffer attribute will de-interleave buffer data.");const t=[];for(let r=0;r<this.count;r++){const o=r*this.data.stride+this.offset;for(let l=0;l<this.itemSize;l++)t.push(this.data.array[o+l])}return new wi(new this.array.constructor(t),this.itemSize,this.normalized)}else return e.interleavedBuffers===void 0&&(e.interleavedBuffers={}),e.interleavedBuffers[this.data.uuid]===void 0&&(e.interleavedBuffers[this.data.uuid]=this.data.clone(e)),new _c(e.interleavedBuffers[this.data.uuid],this.itemSize,this.offset,this.normalized)}toJSON(e){if(e===void 0){console.log("THREE.InterleavedBufferAttribute.toJSON(): Serializing an interleaved buffer attribute will de-interleave buffer data.");const t=[];for(let r=0;r<this.count;r++){const o=r*this.data.stride+this.offset;for(let l=0;l<this.itemSize;l++)t.push(this.data.array[o+l])}return{itemSize:this.itemSize,type:this.array.constructor.name,array:t,normalized:this.normalized}}else return e.interleavedBuffers===void 0&&(e.interleavedBuffers={}),e.interleavedBuffers[this.data.uuid]===void 0&&(e.interleavedBuffers[this.data.uuid]=this.data.toJSON(e)),{isInterleavedBufferAttribute:!0,itemSize:this.itemSize,data:this.data.uuid,offset:this.offset,normalized:this.normalized}}}class ex extends gs{static get type(){return"SpriteMaterial"}constructor(e){super(),this.isSpriteMaterial=!0,this.color=new _t(16777215),this.map=null,this.alphaMap=null,this.rotation=0,this.sizeAttenuation=!0,this.transparent=!0,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.alphaMap=e.alphaMap,this.rotation=e.rotation,this.sizeAttenuation=e.sizeAttenuation,this.fog=e.fog,this}}let to;const ra=new V,no=new V,io=new V,ro=new Ce,sa=new Ce,tx=new Bt,Jl=new V,oa=new V,Ql=new V,H0=new Ce,jd=new Ce,j0=new Ce;class tb extends cn{constructor(e=new ex){if(super(),this.isSprite=!0,this.type="Sprite",to===void 0){to=new An;const t=new Float32Array([-.5,-.5,0,0,0,.5,-.5,0,1,0,.5,.5,0,1,1,-.5,.5,0,0,1]),r=new eb(t,5);to.setIndex([0,1,2,0,2,3]),to.setAttribute("position",new _c(r,3,0,!1)),to.setAttribute("uv",new _c(r,2,3,!1))}this.geometry=to,this.material=e,this.center=new Ce(.5,.5)}raycast(e,t){e.camera===null&&console.error('THREE.Sprite: "Raycaster.camera" needs to be set in order to raycast against sprites.'),no.setFromMatrixScale(this.matrixWorld),tx.copy(e.camera.matrixWorld),this.modelViewMatrix.multiplyMatrices(e.camera.matrixWorldInverse,this.matrixWorld),io.setFromMatrixPosition(this.modelViewMatrix),e.camera.isPerspectiveCamera&&this.material.sizeAttenuation===!1&&no.multiplyScalar(-io.z);const r=this.material.rotation;let o,l;r!==0&&(l=Math.cos(r),o=Math.sin(r));const d=this.center;ec(Jl.set(-.5,-.5,0),io,d,no,o,l),ec(oa.set(.5,-.5,0),io,d,no,o,l),ec(Ql.set(.5,.5,0),io,d,no,o,l),H0.set(0,0),jd.set(1,0),j0.set(1,1);let u=e.ray.intersectTriangle(Jl,oa,Ql,!1,ra);if(u===null&&(ec(oa.set(-.5,.5,0),io,d,no,o,l),jd.set(0,1),u=e.ray.intersectTriangle(Jl,Ql,oa,!1,ra),u===null))return;const h=e.ray.origin.distanceTo(ra);h<e.near||h>e.far||t.push({distance:h,point:ra.clone(),uv:ci.getInterpolation(ra,Jl,oa,Ql,H0,jd,j0,new Ce),face:null,object:this})}copy(e,t){return super.copy(e,t),e.center!==void 0&&this.center.copy(e.center),this.material=e.material,this}}function ec(s,e,t,r,o,l){ro.subVectors(s,t).addScalar(.5).multiply(r),o!==void 0?(sa.x=l*ro.x-o*ro.y,sa.y=o*ro.x+l*ro.y):sa.copy(ro),s.copy(e),s.x+=sa.x,s.y+=sa.y,s.applyMatrix4(tx)}class fa extends gs{static get type(){return"LineBasicMaterial"}constructor(e){super(),this.isLineBasicMaterial=!0,this.color=new _t(16777215),this.map=null,this.linewidth=1,this.linecap="round",this.linejoin="round",this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.linewidth=e.linewidth,this.linecap=e.linecap,this.linejoin=e.linejoin,this.fog=e.fog,this}}const yc=new V,Sc=new V,V0=new Bt,aa=new Ac,tc=new Tc,Vd=new V,G0=new V;class pc extends cn{constructor(e=new An,t=new fa){super(),this.isLine=!0,this.type="Line",this.geometry=e,this.material=t,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}computeLineDistances(){const e=this.geometry;if(e.index===null){const t=e.attributes.position,r=[0];for(let o=1,l=t.count;o<l;o++)yc.fromBufferAttribute(t,o-1),Sc.fromBufferAttribute(t,o),r[o]=r[o-1],r[o]+=yc.distanceTo(Sc);e.setAttribute("lineDistance",new nn(r,1))}else console.warn("THREE.Line.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.");return this}raycast(e,t){const r=this.geometry,o=this.matrixWorld,l=e.params.Line.threshold,d=r.drawRange;if(r.boundingSphere===null&&r.computeBoundingSphere(),tc.copy(r.boundingSphere),tc.applyMatrix4(o),tc.radius+=l,e.ray.intersectsSphere(tc)===!1)return;V0.copy(o).invert(),aa.copy(e.ray).applyMatrix4(V0);const u=l/((this.scale.x+this.scale.y+this.scale.z)/3),h=u*u,g=this.isLineSegments?2:1,v=r.index,y=r.attributes.position;if(v!==null){const M=Math.max(0,d.start),E=Math.min(v.count,d.start+d.count);for(let w=M,S=E-1;w<S;w+=g){const p=v.getX(w),N=v.getX(w+1),C=nc(this,e,aa,h,p,N);C&&t.push(C)}if(this.isLineLoop){const w=v.getX(E-1),S=v.getX(M),p=nc(this,e,aa,h,w,S);p&&t.push(p)}}else{const M=Math.max(0,d.start),E=Math.min(y.count,d.start+d.count);for(let w=M,S=E-1;w<S;w+=g){const p=nc(this,e,aa,h,w,w+1);p&&t.push(p)}if(this.isLineLoop){const w=nc(this,e,aa,h,E-1,M);w&&t.push(w)}}}updateMorphTargets(){const t=this.geometry.morphAttributes,r=Object.keys(t);if(r.length>0){const o=t[r[0]];if(o!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let l=0,d=o.length;l<d;l++){const u=o[l].name||String(l);this.morphTargetInfluences.push(0),this.morphTargetDictionary[u]=l}}}}}function nc(s,e,t,r,o,l){const d=s.geometry.attributes.position;if(yc.fromBufferAttribute(d,o),Sc.fromBufferAttribute(d,l),t.distanceSqToSegment(yc,Sc,Vd,G0)>r)return;Vd.applyMatrix4(s.matrixWorld);const h=e.ray.origin.distanceTo(Vd);if(!(h<e.near||h>e.far))return{distance:h,point:G0.clone().applyMatrix4(s.matrixWorld),index:o,face:null,faceIndex:null,barycoord:null,object:s}}const W0=new V,X0=new V;class nb extends pc{constructor(e,t){super(e,t),this.isLineSegments=!0,this.type="LineSegments"}computeLineDistances(){const e=this.geometry;if(e.index===null){const t=e.attributes.position,r=[];for(let o=0,l=t.count;o<l;o+=2)W0.fromBufferAttribute(t,o),X0.fromBufferAttribute(t,o+1),r[o]=o===0?0:r[o-1],r[o+1]=r[o]+W0.distanceTo(X0);e.setAttribute("lineDistance",new nn(r,1))}else console.warn("THREE.LineSegments.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.");return this}}class ib extends In{constructor(e,t,r,o,l,d,u,h,g){super(e,t,r,o,l,d,u,h,g),this.isCanvasTexture=!0,this.needsUpdate=!0}}class Ui{constructor(){this.type="Curve",this.arcLengthDivisions=200}getPoint(){return console.warn("THREE.Curve: .getPoint() not implemented."),null}getPointAt(e,t){const r=this.getUtoTmapping(e);return this.getPoint(r,t)}getPoints(e=5){const t=[];for(let r=0;r<=e;r++)t.push(this.getPoint(r/e));return t}getSpacedPoints(e=5){const t=[];for(let r=0;r<=e;r++)t.push(this.getPointAt(r/e));return t}getLength(){const e=this.getLengths();return e[e.length-1]}getLengths(e=this.arcLengthDivisions){if(this.cacheArcLengths&&this.cacheArcLengths.length===e+1&&!this.needsUpdate)return this.cacheArcLengths;this.needsUpdate=!1;const t=[];let r,o=this.getPoint(0),l=0;t.push(0);for(let d=1;d<=e;d++)r=this.getPoint(d/e),l+=r.distanceTo(o),t.push(l),o=r;return this.cacheArcLengths=t,t}updateArcLengths(){this.needsUpdate=!0,this.getLengths()}getUtoTmapping(e,t){const r=this.getLengths();let o=0;const l=r.length;let d;t?d=t:d=e*r[l-1];let u=0,h=l-1,g;for(;u<=h;)if(o=Math.floor(u+(h-u)/2),g=r[o]-d,g<0)u=o+1;else if(g>0)h=o-1;else{h=o;break}if(o=h,r[o]===d)return o/(l-1);const v=r[o],y=r[o+1]-v,M=(d-v)/y;return(o+M)/(l-1)}getTangent(e,t){let o=e-1e-4,l=e+1e-4;o<0&&(o=0),l>1&&(l=1);const d=this.getPoint(o),u=this.getPoint(l),h=t||(d.isVector2?new Ce:new V);return h.copy(u).sub(d).normalize(),h}getTangentAt(e,t){const r=this.getUtoTmapping(e);return this.getTangent(r,t)}computeFrenetFrames(e,t){const r=new V,o=[],l=[],d=[],u=new V,h=new Bt;for(let M=0;M<=e;M++){const E=M/e;o[M]=this.getTangentAt(E,new V)}l[0]=new V,d[0]=new V;let g=Number.MAX_VALUE;const v=Math.abs(o[0].x),_=Math.abs(o[0].y),y=Math.abs(o[0].z);v<=g&&(g=v,r.set(1,0,0)),_<=g&&(g=_,r.set(0,1,0)),y<=g&&r.set(0,0,1),u.crossVectors(o[0],r).normalize(),l[0].crossVectors(o[0],u),d[0].crossVectors(o[0],l[0]);for(let M=1;M<=e;M++){if(l[M]=l[M-1].clone(),d[M]=d[M-1].clone(),u.crossVectors(o[M-1],o[M]),u.length()>Number.EPSILON){u.normalize();const E=Math.acos(vn(o[M-1].dot(o[M]),-1,1));l[M].applyMatrix4(h.makeRotationAxis(u,E))}d[M].crossVectors(o[M],l[M])}if(t===!0){let M=Math.acos(vn(l[0].dot(l[e]),-1,1));M/=e,o[0].dot(u.crossVectors(l[0],l[e]))>0&&(M=-M);for(let E=1;E<=e;E++)l[E].applyMatrix4(h.makeRotationAxis(o[E],M*E)),d[E].crossVectors(o[E],l[E])}return{tangents:o,normals:l,binormals:d}}clone(){return new this.constructor().copy(this)}copy(e){return this.arcLengthDivisions=e.arcLengthDivisions,this}toJSON(){const e={metadata:{version:4.6,type:"Curve",generator:"Curve.toJSON"}};return e.arcLengthDivisions=this.arcLengthDivisions,e.type=this.type,e}fromJSON(e){return this.arcLengthDivisions=e.arcLengthDivisions,this}}class sf extends Ui{constructor(e=0,t=0,r=1,o=1,l=0,d=Math.PI*2,u=!1,h=0){super(),this.isEllipseCurve=!0,this.type="EllipseCurve",this.aX=e,this.aY=t,this.xRadius=r,this.yRadius=o,this.aStartAngle=l,this.aEndAngle=d,this.aClockwise=u,this.aRotation=h}getPoint(e,t=new Ce){const r=t,o=Math.PI*2;let l=this.aEndAngle-this.aStartAngle;const d=Math.abs(l)<Number.EPSILON;for(;l<0;)l+=o;for(;l>o;)l-=o;l<Number.EPSILON&&(d?l=0:l=o),this.aClockwise===!0&&!d&&(l===o?l=-o:l=l-o);const u=this.aStartAngle+e*l;let h=this.aX+this.xRadius*Math.cos(u),g=this.aY+this.yRadius*Math.sin(u);if(this.aRotation!==0){const v=Math.cos(this.aRotation),_=Math.sin(this.aRotation),y=h-this.aX,M=g-this.aY;h=y*v-M*_+this.aX,g=y*_+M*v+this.aY}return r.set(h,g)}copy(e){return super.copy(e),this.aX=e.aX,this.aY=e.aY,this.xRadius=e.xRadius,this.yRadius=e.yRadius,this.aStartAngle=e.aStartAngle,this.aEndAngle=e.aEndAngle,this.aClockwise=e.aClockwise,this.aRotation=e.aRotation,this}toJSON(){const e=super.toJSON();return e.aX=this.aX,e.aY=this.aY,e.xRadius=this.xRadius,e.yRadius=this.yRadius,e.aStartAngle=this.aStartAngle,e.aEndAngle=this.aEndAngle,e.aClockwise=this.aClockwise,e.aRotation=this.aRotation,e}fromJSON(e){return super.fromJSON(e),this.aX=e.aX,this.aY=e.aY,this.xRadius=e.xRadius,this.yRadius=e.yRadius,this.aStartAngle=e.aStartAngle,this.aEndAngle=e.aEndAngle,this.aClockwise=e.aClockwise,this.aRotation=e.aRotation,this}}class rb extends sf{constructor(e,t,r,o,l,d){super(e,t,r,r,o,l,d),this.isArcCurve=!0,this.type="ArcCurve"}}function of(){let s=0,e=0,t=0,r=0;function o(l,d,u,h){s=l,e=u,t=-3*l+3*d-2*u-h,r=2*l-2*d+u+h}return{initCatmullRom:function(l,d,u,h,g){o(d,u,g*(u-l),g*(h-d))},initNonuniformCatmullRom:function(l,d,u,h,g,v,_){let y=(d-l)/g-(u-l)/(g+v)+(u-d)/v,M=(u-d)/v-(h-d)/(v+_)+(h-u)/_;y*=v,M*=v,o(d,u,y,M)},calc:function(l){const d=l*l,u=d*l;return s+e*l+t*d+r*u}}}const ic=new V,Gd=new of,Wd=new of,Xd=new of;class sb extends Ui{constructor(e=[],t=!1,r="centripetal",o=.5){super(),this.isCatmullRomCurve3=!0,this.type="CatmullRomCurve3",this.points=e,this.closed=t,this.curveType=r,this.tension=o}getPoint(e,t=new V){const r=t,o=this.points,l=o.length,d=(l-(this.closed?0:1))*e;let u=Math.floor(d),h=d-u;this.closed?u+=u>0?0:(Math.floor(Math.abs(u)/l)+1)*l:h===0&&u===l-1&&(u=l-2,h=1);let g,v;this.closed||u>0?g=o[(u-1)%l]:(ic.subVectors(o[0],o[1]).add(o[0]),g=ic);const _=o[u%l],y=o[(u+1)%l];if(this.closed||u+2<l?v=o[(u+2)%l]:(ic.subVectors(o[l-1],o[l-2]).add(o[l-1]),v=ic),this.curveType==="centripetal"||this.curveType==="chordal"){const M=this.curveType==="chordal"?.5:.25;let E=Math.pow(g.distanceToSquared(_),M),w=Math.pow(_.distanceToSquared(y),M),S=Math.pow(y.distanceToSquared(v),M);w<1e-4&&(w=1),E<1e-4&&(E=w),S<1e-4&&(S=w),Gd.initNonuniformCatmullRom(g.x,_.x,y.x,v.x,E,w,S),Wd.initNonuniformCatmullRom(g.y,_.y,y.y,v.y,E,w,S),Xd.initNonuniformCatmullRom(g.z,_.z,y.z,v.z,E,w,S)}else this.curveType==="catmullrom"&&(Gd.initCatmullRom(g.x,_.x,y.x,v.x,this.tension),Wd.initCatmullRom(g.y,_.y,y.y,v.y,this.tension),Xd.initCatmullRom(g.z,_.z,y.z,v.z,this.tension));return r.set(Gd.calc(h),Wd.calc(h),Xd.calc(h)),r}copy(e){super.copy(e),this.points=[];for(let t=0,r=e.points.length;t<r;t++){const o=e.points[t];this.points.push(o.clone())}return this.closed=e.closed,this.curveType=e.curveType,this.tension=e.tension,this}toJSON(){const e=super.toJSON();e.points=[];for(let t=0,r=this.points.length;t<r;t++){const o=this.points[t];e.points.push(o.toArray())}return e.closed=this.closed,e.curveType=this.curveType,e.tension=this.tension,e}fromJSON(e){super.fromJSON(e),this.points=[];for(let t=0,r=e.points.length;t<r;t++){const o=e.points[t];this.points.push(new V().fromArray(o))}return this.closed=e.closed,this.curveType=e.curveType,this.tension=e.tension,this}}function Y0(s,e,t,r,o){const l=(r-e)*.5,d=(o-t)*.5,u=s*s,h=s*u;return(2*t-2*r+l+d)*h+(-3*t+3*r-2*l-d)*u+l*s+t}function ob(s,e){const t=1-s;return t*t*e}function ab(s,e){return 2*(1-s)*s*e}function lb(s,e){return s*s*e}function pa(s,e,t,r){return ob(s,e)+ab(s,t)+lb(s,r)}function cb(s,e){const t=1-s;return t*t*t*e}function ub(s,e){const t=1-s;return 3*t*t*s*e}function db(s,e){return 3*(1-s)*s*s*e}function hb(s,e){return s*s*s*e}function ma(s,e,t,r,o){return cb(s,e)+ub(s,t)+db(s,r)+hb(s,o)}class nx extends Ui{constructor(e=new Ce,t=new Ce,r=new Ce,o=new Ce){super(),this.isCubicBezierCurve=!0,this.type="CubicBezierCurve",this.v0=e,this.v1=t,this.v2=r,this.v3=o}getPoint(e,t=new Ce){const r=t,o=this.v0,l=this.v1,d=this.v2,u=this.v3;return r.set(ma(e,o.x,l.x,d.x,u.x),ma(e,o.y,l.y,d.y,u.y)),r}copy(e){return super.copy(e),this.v0.copy(e.v0),this.v1.copy(e.v1),this.v2.copy(e.v2),this.v3.copy(e.v3),this}toJSON(){const e=super.toJSON();return e.v0=this.v0.toArray(),e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e.v3=this.v3.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v0.fromArray(e.v0),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this.v3.fromArray(e.v3),this}}class fb extends Ui{constructor(e=new V,t=new V,r=new V,o=new V){super(),this.isCubicBezierCurve3=!0,this.type="CubicBezierCurve3",this.v0=e,this.v1=t,this.v2=r,this.v3=o}getPoint(e,t=new V){const r=t,o=this.v0,l=this.v1,d=this.v2,u=this.v3;return r.set(ma(e,o.x,l.x,d.x,u.x),ma(e,o.y,l.y,d.y,u.y),ma(e,o.z,l.z,d.z,u.z)),r}copy(e){return super.copy(e),this.v0.copy(e.v0),this.v1.copy(e.v1),this.v2.copy(e.v2),this.v3.copy(e.v3),this}toJSON(){const e=super.toJSON();return e.v0=this.v0.toArray(),e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e.v3=this.v3.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v0.fromArray(e.v0),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this.v3.fromArray(e.v3),this}}class ix extends Ui{constructor(e=new Ce,t=new Ce){super(),this.isLineCurve=!0,this.type="LineCurve",this.v1=e,this.v2=t}getPoint(e,t=new Ce){const r=t;return e===1?r.copy(this.v2):(r.copy(this.v2).sub(this.v1),r.multiplyScalar(e).add(this.v1)),r}getPointAt(e,t){return this.getPoint(e,t)}getTangent(e,t=new Ce){return t.subVectors(this.v2,this.v1).normalize()}getTangentAt(e,t){return this.getTangent(e,t)}copy(e){return super.copy(e),this.v1.copy(e.v1),this.v2.copy(e.v2),this}toJSON(){const e=super.toJSON();return e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this}}class pb extends Ui{constructor(e=new V,t=new V){super(),this.isLineCurve3=!0,this.type="LineCurve3",this.v1=e,this.v2=t}getPoint(e,t=new V){const r=t;return e===1?r.copy(this.v2):(r.copy(this.v2).sub(this.v1),r.multiplyScalar(e).add(this.v1)),r}getPointAt(e,t){return this.getPoint(e,t)}getTangent(e,t=new V){return t.subVectors(this.v2,this.v1).normalize()}getTangentAt(e,t){return this.getTangent(e,t)}copy(e){return super.copy(e),this.v1.copy(e.v1),this.v2.copy(e.v2),this}toJSON(){const e=super.toJSON();return e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this}}class rx extends Ui{constructor(e=new Ce,t=new Ce,r=new Ce){super(),this.isQuadraticBezierCurve=!0,this.type="QuadraticBezierCurve",this.v0=e,this.v1=t,this.v2=r}getPoint(e,t=new Ce){const r=t,o=this.v0,l=this.v1,d=this.v2;return r.set(pa(e,o.x,l.x,d.x),pa(e,o.y,l.y,d.y)),r}copy(e){return super.copy(e),this.v0.copy(e.v0),this.v1.copy(e.v1),this.v2.copy(e.v2),this}toJSON(){const e=super.toJSON();return e.v0=this.v0.toArray(),e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v0.fromArray(e.v0),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this}}class mb extends Ui{constructor(e=new V,t=new V,r=new V){super(),this.isQuadraticBezierCurve3=!0,this.type="QuadraticBezierCurve3",this.v0=e,this.v1=t,this.v2=r}getPoint(e,t=new V){const r=t,o=this.v0,l=this.v1,d=this.v2;return r.set(pa(e,o.x,l.x,d.x),pa(e,o.y,l.y,d.y),pa(e,o.z,l.z,d.z)),r}copy(e){return super.copy(e),this.v0.copy(e.v0),this.v1.copy(e.v1),this.v2.copy(e.v2),this}toJSON(){const e=super.toJSON();return e.v0=this.v0.toArray(),e.v1=this.v1.toArray(),e.v2=this.v2.toArray(),e}fromJSON(e){return super.fromJSON(e),this.v0.fromArray(e.v0),this.v1.fromArray(e.v1),this.v2.fromArray(e.v2),this}}class sx extends Ui{constructor(e=[]){super(),this.isSplineCurve=!0,this.type="SplineCurve",this.points=e}getPoint(e,t=new Ce){const r=t,o=this.points,l=(o.length-1)*e,d=Math.floor(l),u=l-d,h=o[d===0?d:d-1],g=o[d],v=o[d>o.length-2?o.length-1:d+1],_=o[d>o.length-3?o.length-1:d+2];return r.set(Y0(u,h.x,g.x,v.x,_.x),Y0(u,h.y,g.y,v.y,_.y)),r}copy(e){super.copy(e),this.points=[];for(let t=0,r=e.points.length;t<r;t++){const o=e.points[t];this.points.push(o.clone())}return this}toJSON(){const e=super.toJSON();e.points=[];for(let t=0,r=this.points.length;t<r;t++){const o=this.points[t];e.points.push(o.toArray())}return e}fromJSON(e){super.fromJSON(e),this.points=[];for(let t=0,r=e.points.length;t<r;t++){const o=e.points[t];this.points.push(new Ce().fromArray(o))}return this}}var $0=Object.freeze({__proto__:null,ArcCurve:rb,CatmullRomCurve3:sb,CubicBezierCurve:nx,CubicBezierCurve3:fb,EllipseCurve:sf,LineCurve:ix,LineCurve3:pb,QuadraticBezierCurve:rx,QuadraticBezierCurve3:mb,SplineCurve:sx});class gb extends Ui{constructor(){super(),this.type="CurvePath",this.curves=[],this.autoClose=!1}add(e){this.curves.push(e)}closePath(){const e=this.curves[0].getPoint(0),t=this.curves[this.curves.length-1].getPoint(1);if(!e.equals(t)){const r=e.isVector2===!0?"LineCurve":"LineCurve3";this.curves.push(new $0[r](t,e))}return this}getPoint(e,t){const r=e*this.getLength(),o=this.getCurveLengths();let l=0;for(;l<o.length;){if(o[l]>=r){const d=o[l]-r,u=this.curves[l],h=u.getLength(),g=h===0?0:1-d/h;return u.getPointAt(g,t)}l++}return null}getLength(){const e=this.getCurveLengths();return e[e.length-1]}updateArcLengths(){this.needsUpdate=!0,this.cacheLengths=null,this.getCurveLengths()}getCurveLengths(){if(this.cacheLengths&&this.cacheLengths.length===this.curves.length)return this.cacheLengths;const e=[];let t=0;for(let r=0,o=this.curves.length;r<o;r++)t+=this.curves[r].getLength(),e.push(t);return this.cacheLengths=e,e}getSpacedPoints(e=40){const t=[];for(let r=0;r<=e;r++)t.push(this.getPoint(r/e));return this.autoClose&&t.push(t[0]),t}getPoints(e=12){const t=[];let r;for(let o=0,l=this.curves;o<l.length;o++){const d=l[o],u=d.isEllipseCurve?e*2:d.isLineCurve||d.isLineCurve3?1:d.isSplineCurve?e*d.points.length:e,h=d.getPoints(u);for(let g=0;g<h.length;g++){const v=h[g];r&&r.equals(v)||(t.push(v),r=v)}}return this.autoClose&&t.length>1&&!t[t.length-1].equals(t[0])&&t.push(t[0]),t}copy(e){super.copy(e),this.curves=[];for(let t=0,r=e.curves.length;t<r;t++){const o=e.curves[t];this.curves.push(o.clone())}return this.autoClose=e.autoClose,this}toJSON(){const e=super.toJSON();e.autoClose=this.autoClose,e.curves=[];for(let t=0,r=this.curves.length;t<r;t++){const o=this.curves[t];e.curves.push(o.toJSON())}return e}fromJSON(e){super.fromJSON(e),this.autoClose=e.autoClose,this.curves=[];for(let t=0,r=e.curves.length;t<r;t++){const o=e.curves[t];this.curves.push(new $0[o.type]().fromJSON(o))}return this}}class q0 extends gb{constructor(e){super(),this.type="Path",this.currentPoint=new Ce,e&&this.setFromPoints(e)}setFromPoints(e){this.moveTo(e[0].x,e[0].y);for(let t=1,r=e.length;t<r;t++)this.lineTo(e[t].x,e[t].y);return this}moveTo(e,t){return this.currentPoint.set(e,t),this}lineTo(e,t){const r=new ix(this.currentPoint.clone(),new Ce(e,t));return this.curves.push(r),this.currentPoint.set(e,t),this}quadraticCurveTo(e,t,r,o){const l=new rx(this.currentPoint.clone(),new Ce(e,t),new Ce(r,o));return this.curves.push(l),this.currentPoint.set(r,o),this}bezierCurveTo(e,t,r,o,l,d){const u=new nx(this.currentPoint.clone(),new Ce(e,t),new Ce(r,o),new Ce(l,d));return this.curves.push(u),this.currentPoint.set(l,d),this}splineThru(e){const t=[this.currentPoint.clone()].concat(e),r=new sx(t);return this.curves.push(r),this.currentPoint.copy(e[e.length-1]),this}arc(e,t,r,o,l,d){const u=this.currentPoint.x,h=this.currentPoint.y;return this.absarc(e+u,t+h,r,o,l,d),this}absarc(e,t,r,o,l,d){return this.absellipse(e,t,r,r,o,l,d),this}ellipse(e,t,r,o,l,d,u,h){const g=this.currentPoint.x,v=this.currentPoint.y;return this.absellipse(e+g,t+v,r,o,l,d,u,h),this}absellipse(e,t,r,o,l,d,u,h){const g=new sf(e,t,r,o,l,d,u,h);if(this.curves.length>0){const _=g.getPoint(0);_.equals(this.currentPoint)||this.lineTo(_.x,_.y)}this.curves.push(g);const v=g.getPoint(1);return this.currentPoint.copy(v),this}copy(e){return super.copy(e),this.currentPoint.copy(e.currentPoint),this}toJSON(){const e=super.toJSON();return e.currentPoint=this.currentPoint.toArray(),e}fromJSON(e){return super.fromJSON(e),this.currentPoint.fromArray(e.currentPoint),this}}class va extends An{constructor(e=1,t=1,r=1,o=32,l=1,d=!1,u=0,h=Math.PI*2){super(),this.type="CylinderGeometry",this.parameters={radiusTop:e,radiusBottom:t,height:r,radialSegments:o,heightSegments:l,openEnded:d,thetaStart:u,thetaLength:h};const g=this;o=Math.floor(o),l=Math.floor(l);const v=[],_=[],y=[],M=[];let E=0;const w=[],S=r/2;let p=0;N(),d===!1&&(e>0&&C(!0),t>0&&C(!1)),this.setIndex(v),this.setAttribute("position",new nn(_,3)),this.setAttribute("normal",new nn(y,3)),this.setAttribute("uv",new nn(M,2));function N(){const T=new V,B=new V;let O=0;const I=(t-e)/r;for(let U=0;U<=l;U++){const P=[],b=U/l,z=b*(t-e)+e;for(let ee=0;ee<=o;ee++){const q=ee/o,le=q*h+u,he=Math.sin(le),se=Math.cos(le);B.x=z*he,B.y=-b*r+S,B.z=z*se,_.push(B.x,B.y,B.z),T.set(he,I,se).normalize(),y.push(T.x,T.y,T.z),M.push(q,1-b),P.push(E++)}w.push(P)}for(let U=0;U<o;U++)for(let P=0;P<l;P++){const b=w[P][U],z=w[P+1][U],ee=w[P+1][U+1],q=w[P][U+1];(e>0||P!==0)&&(v.push(b,z,q),O+=3),(t>0||P!==l-1)&&(v.push(z,ee,q),O+=3)}g.addGroup(p,O,0),p+=O}function C(T){const B=E,O=new Ce,I=new V;let U=0;const P=T===!0?e:t,b=T===!0?1:-1;for(let ee=1;ee<=o;ee++)_.push(0,S*b,0),y.push(0,b,0),M.push(.5,.5),E++;const z=E;for(let ee=0;ee<=o;ee++){const le=ee/o*h+u,he=Math.cos(le),se=Math.sin(le);I.x=P*se,I.y=S*b,I.z=P*he,_.push(I.x,I.y,I.z),y.push(0,b,0),O.x=he*.5+.5,O.y=se*.5*b+.5,M.push(O.x,O.y),E++}for(let ee=0;ee<o;ee++){const q=B+ee,le=z+ee;T===!0?v.push(le,le+1,q):v.push(le+1,le,q),U+=3}g.addGroup(p,U,T===!0?1:2),p+=U}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(e){return new va(e.radiusTop,e.radiusBottom,e.height,e.radialSegments,e.heightSegments,e.openEnded,e.thetaStart,e.thetaLength)}}class ox extends q0{constructor(e){super(e),this.uuid=nr(),this.type="Shape",this.holes=[]}getPointsHoles(e){const t=[];for(let r=0,o=this.holes.length;r<o;r++)t[r]=this.holes[r].getPoints(e);return t}extractPoints(e){return{shape:this.getPoints(e),holes:this.getPointsHoles(e)}}copy(e){super.copy(e),this.holes=[];for(let t=0,r=e.holes.length;t<r;t++){const o=e.holes[t];this.holes.push(o.clone())}return this}toJSON(){const e=super.toJSON();e.uuid=this.uuid,e.holes=[];for(let t=0,r=this.holes.length;t<r;t++){const o=this.holes[t];e.holes.push(o.toJSON())}return e}fromJSON(e){super.fromJSON(e),this.uuid=e.uuid,this.holes=[];for(let t=0,r=e.holes.length;t<r;t++){const o=e.holes[t];this.holes.push(new q0().fromJSON(o))}return this}}const xb={triangulate:function(s,e,t=2){const r=e&&e.length,o=r?e[0]*t:s.length;let l=ax(s,0,o,t,!0);const d=[];if(!l||l.next===l.prev)return d;let u,h,g,v,_,y,M;if(r&&(l=Mb(s,e,l,t)),s.length>80*t){u=g=s[0],h=v=s[1];for(let E=t;E<o;E+=t)_=s[E],y=s[E+1],_<u&&(u=_),y<h&&(h=y),_>g&&(g=_),y>v&&(v=y);M=Math.max(g-u,v-h),M=M!==0?32767/M:0}return _a(l,d,t,u,h,M,0),d}};function ax(s,e,t,r,o){let l,d;if(o===Db(s,e,t,r)>0)for(l=e;l<t;l+=r)d=K0(l,s[l],s[l+1],d);else for(l=t-r;l>=e;l-=r)d=K0(l,s[l],s[l+1],d);return d&&Rc(d,d.next)&&(Sa(d),d=d.next),d}function ps(s,e){if(!s)return s;e||(e=s);let t=s,r;do if(r=!1,!t.steiner&&(Rc(t,t.next)||$t(t.prev,t,t.next)===0)){if(Sa(t),t=e=t.prev,t===t.next)break;r=!0}else t=t.next;while(r||t!==e);return e}function _a(s,e,t,r,o,l,d){if(!s)return;!d&&l&&Ab(s,r,o,l);let u=s,h,g;for(;s.prev!==s.next;){if(h=s.prev,g=s.next,l?_b(s,r,o,l):vb(s)){e.push(h.i/t|0),e.push(s.i/t|0),e.push(g.i/t|0),Sa(s),s=g.next,u=g.next;continue}if(s=g,s===u){d?d===1?(s=yb(ps(s),e,t),_a(s,e,t,r,o,l,2)):d===2&&Sb(s,e,t,r,o,l):_a(ps(s),e,t,r,o,l,1);break}}}function vb(s){const e=s.prev,t=s,r=s.next;if($t(e,t,r)>=0)return!1;const o=e.x,l=t.x,d=r.x,u=e.y,h=t.y,g=r.y,v=o<l?o<d?o:d:l<d?l:d,_=u<h?u<g?u:g:h<g?h:g,y=o>l?o>d?o:d:l>d?l:d,M=u>h?u>g?u:g:h>g?h:g;let E=r.next;for(;E!==e;){if(E.x>=v&&E.x<=y&&E.y>=_&&E.y<=M&&ao(o,u,l,h,d,g,E.x,E.y)&&$t(E.prev,E,E.next)>=0)return!1;E=E.next}return!0}function _b(s,e,t,r){const o=s.prev,l=s,d=s.next;if($t(o,l,d)>=0)return!1;const u=o.x,h=l.x,g=d.x,v=o.y,_=l.y,y=d.y,M=u<h?u<g?u:g:h<g?h:g,E=v<_?v<y?v:y:_<y?_:y,w=u>h?u>g?u:g:h>g?h:g,S=v>_?v>y?v:y:_>y?_:y,p=Fh(M,E,e,t,r),N=Fh(w,S,e,t,r);let C=s.prevZ,T=s.nextZ;for(;C&&C.z>=p&&T&&T.z<=N;){if(C.x>=M&&C.x<=w&&C.y>=E&&C.y<=S&&C!==o&&C!==d&&ao(u,v,h,_,g,y,C.x,C.y)&&$t(C.prev,C,C.next)>=0||(C=C.prevZ,T.x>=M&&T.x<=w&&T.y>=E&&T.y<=S&&T!==o&&T!==d&&ao(u,v,h,_,g,y,T.x,T.y)&&$t(T.prev,T,T.next)>=0))return!1;T=T.nextZ}for(;C&&C.z>=p;){if(C.x>=M&&C.x<=w&&C.y>=E&&C.y<=S&&C!==o&&C!==d&&ao(u,v,h,_,g,y,C.x,C.y)&&$t(C.prev,C,C.next)>=0)return!1;C=C.prevZ}for(;T&&T.z<=N;){if(T.x>=M&&T.x<=w&&T.y>=E&&T.y<=S&&T!==o&&T!==d&&ao(u,v,h,_,g,y,T.x,T.y)&&$t(T.prev,T,T.next)>=0)return!1;T=T.nextZ}return!0}function yb(s,e,t){let r=s;do{const o=r.prev,l=r.next.next;!Rc(o,l)&&lx(o,r,r.next,l)&&ya(o,l)&&ya(l,o)&&(e.push(o.i/t|0),e.push(r.i/t|0),e.push(l.i/t|0),Sa(r),Sa(r.next),r=s=l),r=r.next}while(r!==s);return ps(r)}function Sb(s,e,t,r,o,l){let d=s;do{let u=d.next.next;for(;u!==d.prev;){if(d.i!==u.i&&Nb(d,u)){let h=cx(d,u);d=ps(d,d.next),h=ps(h,h.next),_a(d,e,t,r,o,l,0),_a(h,e,t,r,o,l,0);return}u=u.next}d=d.next}while(d!==s)}function Mb(s,e,t,r){const o=[];let l,d,u,h,g;for(l=0,d=e.length;l<d;l++)u=e[l]*r,h=l<d-1?e[l+1]*r:s.length,g=ax(s,u,h,r,!1),g===g.next&&(g.steiner=!0),o.push(Rb(g));for(o.sort(Eb),l=0;l<o.length;l++)t=wb(o[l],t);return t}function Eb(s,e){return s.x-e.x}function wb(s,e){const t=bb(s,e);if(!t)return e;const r=cx(t,s);return ps(r,r.next),ps(t,t.next)}function bb(s,e){let t=e,r=-1/0,o;const l=s.x,d=s.y;do{if(d<=t.y&&d>=t.next.y&&t.next.y!==t.y){const y=t.x+(d-t.y)*(t.next.x-t.x)/(t.next.y-t.y);if(y<=l&&y>r&&(r=y,o=t.x<t.next.x?t:t.next,y===l))return o}t=t.next}while(t!==e);if(!o)return null;const u=o,h=o.x,g=o.y;let v=1/0,_;t=o;do l>=t.x&&t.x>=h&&l!==t.x&&ao(d<g?l:r,d,h,g,d<g?r:l,d,t.x,t.y)&&(_=Math.abs(d-t.y)/(l-t.x),ya(t,s)&&(_<v||_===v&&(t.x>o.x||t.x===o.x&&Tb(o,t)))&&(o=t,v=_)),t=t.next;while(t!==u);return o}function Tb(s,e){return $t(s.prev,s,e.prev)<0&&$t(e.next,s,s.next)<0}function Ab(s,e,t,r){let o=s;do o.z===0&&(o.z=Fh(o.x,o.y,e,t,r)),o.prevZ=o.prev,o.nextZ=o.next,o=o.next;while(o!==s);o.prevZ.nextZ=null,o.prevZ=null,Cb(o)}function Cb(s){let e,t,r,o,l,d,u,h,g=1;do{for(t=s,s=null,l=null,d=0;t;){for(d++,r=t,u=0,e=0;e<g&&(u++,r=r.nextZ,!!r);e++);for(h=g;u>0||h>0&&r;)u!==0&&(h===0||!r||t.z<=r.z)?(o=t,t=t.nextZ,u--):(o=r,r=r.nextZ,h--),l?l.nextZ=o:s=o,o.prevZ=l,l=o;t=r}l.nextZ=null,g*=2}while(d>1);return s}function Fh(s,e,t,r,o){return s=(s-t)*o|0,e=(e-r)*o|0,s=(s|s<<8)&16711935,s=(s|s<<4)&252645135,s=(s|s<<2)&858993459,s=(s|s<<1)&1431655765,e=(e|e<<8)&16711935,e=(e|e<<4)&252645135,e=(e|e<<2)&858993459,e=(e|e<<1)&1431655765,s|e<<1}function Rb(s){let e=s,t=s;do(e.x<t.x||e.x===t.x&&e.y<t.y)&&(t=e),e=e.next;while(e!==s);return t}function ao(s,e,t,r,o,l,d,u){return(o-d)*(e-u)>=(s-d)*(l-u)&&(s-d)*(r-u)>=(t-d)*(e-u)&&(t-d)*(l-u)>=(o-d)*(r-u)}function Nb(s,e){return s.next.i!==e.i&&s.prev.i!==e.i&&!Pb(s,e)&&(ya(s,e)&&ya(e,s)&&Lb(s,e)&&($t(s.prev,s,e.prev)||$t(s,e.prev,e))||Rc(s,e)&&$t(s.prev,s,s.next)>0&&$t(e.prev,e,e.next)>0)}function $t(s,e,t){return(e.y-s.y)*(t.x-e.x)-(e.x-s.x)*(t.y-e.y)}function Rc(s,e){return s.x===e.x&&s.y===e.y}function lx(s,e,t,r){const o=sc($t(s,e,t)),l=sc($t(s,e,r)),d=sc($t(t,r,s)),u=sc($t(t,r,e));return!!(o!==l&&d!==u||o===0&&rc(s,t,e)||l===0&&rc(s,r,e)||d===0&&rc(t,s,r)||u===0&&rc(t,e,r))}function rc(s,e,t){return e.x<=Math.max(s.x,t.x)&&e.x>=Math.min(s.x,t.x)&&e.y<=Math.max(s.y,t.y)&&e.y>=Math.min(s.y,t.y)}function sc(s){return s>0?1:s<0?-1:0}function Pb(s,e){let t=s;do{if(t.i!==s.i&&t.next.i!==s.i&&t.i!==e.i&&t.next.i!==e.i&&lx(t,t.next,s,e))return!0;t=t.next}while(t!==s);return!1}function ya(s,e){return $t(s.prev,s,s.next)<0?$t(s,e,s.next)>=0&&$t(s,s.prev,e)>=0:$t(s,e,s.prev)<0||$t(s,s.next,e)<0}function Lb(s,e){let t=s,r=!1;const o=(s.x+e.x)/2,l=(s.y+e.y)/2;do t.y>l!=t.next.y>l&&t.next.y!==t.y&&o<(t.next.x-t.x)*(l-t.y)/(t.next.y-t.y)+t.x&&(r=!r),t=t.next;while(t!==s);return r}function cx(s,e){const t=new zh(s.i,s.x,s.y),r=new zh(e.i,e.x,e.y),o=s.next,l=e.prev;return s.next=e,e.prev=s,t.next=o,o.prev=t,r.next=t,t.prev=r,l.next=r,r.prev=l,r}function K0(s,e,t,r){const o=new zh(s,e,t);return r?(o.next=r.next,o.prev=r,r.next.prev=o,r.next=o):(o.prev=o,o.next=o),o}function Sa(s){s.next.prev=s.prev,s.prev.next=s.next,s.prevZ&&(s.prevZ.nextZ=s.nextZ),s.nextZ&&(s.nextZ.prevZ=s.prevZ)}function zh(s,e,t){this.i=s,this.x=e,this.y=t,this.prev=null,this.next=null,this.z=0,this.prevZ=null,this.nextZ=null,this.steiner=!1}function Db(s,e,t,r){let o=0;for(let l=e,d=t-r;l<t;l+=r)o+=(s[d]-s[l])*(s[l+1]+s[d+1]),d=l;return o}class ga{static area(e){const t=e.length;let r=0;for(let o=t-1,l=0;l<t;o=l++)r+=e[o].x*e[l].y-e[l].x*e[o].y;return r*.5}static isClockWise(e){return ga.area(e)<0}static triangulateShape(e,t){const r=[],o=[],l=[];Z0(e),J0(r,e);let d=e.length;t.forEach(Z0);for(let h=0;h<t.length;h++)o.push(d),d+=t[h].length,J0(r,t[h]);const u=xb.triangulate(r,o);for(let h=0;h<u.length;h+=3)l.push(u.slice(h,h+3));return l}}function Z0(s){const e=s.length;e>2&&s[e-1].equals(s[0])&&s.pop()}function J0(s,e){for(let t=0;t<e.length;t++)s.push(e[t].x),s.push(e[t].y)}class Ma extends An{constructor(e=.5,t=1,r=32,o=1,l=0,d=Math.PI*2){super(),this.type="RingGeometry",this.parameters={innerRadius:e,outerRadius:t,thetaSegments:r,phiSegments:o,thetaStart:l,thetaLength:d},r=Math.max(3,r),o=Math.max(1,o);const u=[],h=[],g=[],v=[];let _=e;const y=(t-e)/o,M=new V,E=new Ce;for(let w=0;w<=o;w++){for(let S=0;S<=r;S++){const p=l+S/r*d;M.x=_*Math.cos(p),M.y=_*Math.sin(p),h.push(M.x,M.y,M.z),g.push(0,0,1),E.x=(M.x/t+1)/2,E.y=(M.y/t+1)/2,v.push(E.x,E.y)}_+=y}for(let w=0;w<o;w++){const S=w*(r+1);for(let p=0;p<r;p++){const N=p+S,C=N,T=N+r+1,B=N+r+2,O=N+1;u.push(C,T,O),u.push(T,B,O)}}this.setIndex(u),this.setAttribute("position",new nn(h,3)),this.setAttribute("normal",new nn(g,3)),this.setAttribute("uv",new nn(v,2))}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(e){return new Ma(e.innerRadius,e.outerRadius,e.thetaSegments,e.phiSegments,e.thetaStart,e.thetaLength)}}class af extends An{constructor(e=new ox([new Ce(0,.5),new Ce(-.5,-.5),new Ce(.5,-.5)]),t=12){super(),this.type="ShapeGeometry",this.parameters={shapes:e,curveSegments:t};const r=[],o=[],l=[],d=[];let u=0,h=0;if(Array.isArray(e)===!1)g(e);else for(let v=0;v<e.length;v++)g(e[v]),this.addGroup(u,h,v),u+=h,h=0;this.setIndex(r),this.setAttribute("position",new nn(o,3)),this.setAttribute("normal",new nn(l,3)),this.setAttribute("uv",new nn(d,2));function g(v){const _=o.length/3,y=v.extractPoints(t);let M=y.shape;const E=y.holes;ga.isClockWise(M)===!1&&(M=M.reverse());for(let S=0,p=E.length;S<p;S++){const N=E[S];ga.isClockWise(N)===!0&&(E[S]=N.reverse())}const w=ga.triangulateShape(M,E);for(let S=0,p=E.length;S<p;S++){const N=E[S];M=M.concat(N)}for(let S=0,p=M.length;S<p;S++){const N=M[S];o.push(N.x,N.y,0),l.push(0,0,1),d.push(N.x,N.y)}for(let S=0,p=w.length;S<p;S++){const N=w[S],C=N[0]+_,T=N[1]+_,B=N[2]+_;r.push(C,T,B),h+=3}}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}toJSON(){const e=super.toJSON(),t=this.parameters.shapes;return Ib(t,e)}static fromJSON(e,t){const r=[];for(let o=0,l=e.shapes.length;o<l;o++){const d=t[e.shapes[o]];r.push(d)}return new af(r,e.curveSegments)}}function Ib(s,e){if(e.shapes=[],Array.isArray(s))for(let t=0,r=s.length;t<r;t++){const o=s[t];e.shapes.push(o.uuid)}else e.shapes.push(s.uuid);return e}class Zt extends gs{static get type(){return"MeshStandardMaterial"}constructor(e){super(),this.isMeshStandardMaterial=!0,this.defines={STANDARD:""},this.color=new _t(16777215),this.roughness=1,this.metalness=0,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new _t(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=Og,this.normalScale=new Ce(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.roughnessMap=null,this.metalnessMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Ii,this.envMapIntensity=1,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap="round",this.wireframeLinejoin="round",this.flatShading=!1,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.defines={STANDARD:""},this.color.copy(e.color),this.roughness=e.roughness,this.metalness=e.metalness,this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.emissive.copy(e.emissive),this.emissiveMap=e.emissiveMap,this.emissiveIntensity=e.emissiveIntensity,this.bumpMap=e.bumpMap,this.bumpScale=e.bumpScale,this.normalMap=e.normalMap,this.normalMapType=e.normalMapType,this.normalScale.copy(e.normalScale),this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.roughnessMap=e.roughnessMap,this.metalnessMap=e.metalnessMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.envMapIntensity=e.envMapIntensity,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.flatShading=e.flatShading,this.fog=e.fog,this}}class ux extends cn{constructor(e,t=1){super(),this.isLight=!0,this.type="Light",this.color=new _t(e),this.intensity=t}dispose(){}copy(e,t){return super.copy(e,t),this.color.copy(e.color),this.intensity=e.intensity,this}toJSON(e){const t=super.toJSON(e);return t.object.color=this.color.getHex(),t.object.intensity=this.intensity,this.groundColor!==void 0&&(t.object.groundColor=this.groundColor.getHex()),this.distance!==void 0&&(t.object.distance=this.distance),this.angle!==void 0&&(t.object.angle=this.angle),this.decay!==void 0&&(t.object.decay=this.decay),this.penumbra!==void 0&&(t.object.penumbra=this.penumbra),this.shadow!==void 0&&(t.object.shadow=this.shadow.toJSON()),this.target!==void 0&&(t.object.target=this.target.uuid),t}}class Ub extends ux{constructor(e,t,r){super(e,r),this.isHemisphereLight=!0,this.type="HemisphereLight",this.position.copy(cn.DEFAULT_UP),this.updateMatrix(),this.groundColor=new _t(t)}copy(e,t){return super.copy(e,t),this.groundColor.copy(e.groundColor),this}}const Yd=new Bt,Q0=new V,eg=new V;class Ob{constructor(e){this.camera=e,this.intensity=1,this.bias=0,this.normalBias=0,this.radius=1,this.blurSamples=8,this.mapSize=new Ce(512,512),this.map=null,this.mapPass=null,this.matrix=new Bt,this.autoUpdate=!0,this.needsUpdate=!1,this._frustum=new tf,this._frameExtents=new Ce(1,1),this._viewportCount=1,this._viewports=[new Jt(0,0,1,1)]}getViewportCount(){return this._viewportCount}getFrustum(){return this._frustum}updateMatrices(e){const t=this.camera,r=this.matrix;Q0.setFromMatrixPosition(e.matrixWorld),t.position.copy(Q0),eg.setFromMatrixPosition(e.target.matrixWorld),t.lookAt(eg),t.updateMatrixWorld(),Yd.multiplyMatrices(t.projectionMatrix,t.matrixWorldInverse),this._frustum.setFromProjectionMatrix(Yd),r.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1),r.multiply(Yd)}getViewport(e){return this._viewports[e]}getFrameExtents(){return this._frameExtents}dispose(){this.map&&this.map.dispose(),this.mapPass&&this.mapPass.dispose()}copy(e){return this.camera=e.camera.clone(),this.intensity=e.intensity,this.bias=e.bias,this.radius=e.radius,this.mapSize.copy(e.mapSize),this}clone(){return new this.constructor().copy(this)}toJSON(){const e={};return this.intensity!==1&&(e.intensity=this.intensity),this.bias!==0&&(e.bias=this.bias),this.normalBias!==0&&(e.normalBias=this.normalBias),this.radius!==1&&(e.radius=this.radius),(this.mapSize.x!==512||this.mapSize.y!==512)&&(e.mapSize=this.mapSize.toArray()),e.camera=this.camera.toJSON(!1).object,delete e.camera.matrix,e}}class kb extends Ob{constructor(){super(new $g(-5,5,5,-5,.5,500)),this.isDirectionalLightShadow=!0}}class tg extends ux{constructor(e,t){super(e,t),this.isDirectionalLight=!0,this.type="DirectionalLight",this.position.copy(cn.DEFAULT_UP),this.updateMatrix(),this.target=new cn,this.shadow=new kb}dispose(){this.shadow.dispose()}copy(e){return super.copy(e),this.target=e.target.clone(),this.shadow=e.shadow.clone(),this}}const ng=new Bt;class Fb{constructor(e,t,r=0,o=1/0){this.ray=new Ac(e,t),this.near=r,this.far=o,this.camera=null,this.layers=new ef,this.params={Mesh:{},Line:{threshold:1},LOD:{},Points:{threshold:1},Sprite:{}}}set(e,t){this.ray.set(e,t)}setFromCamera(e,t){t.isPerspectiveCamera?(this.ray.origin.setFromMatrixPosition(t.matrixWorld),this.ray.direction.set(e.x,e.y,.5).unproject(t).sub(this.ray.origin).normalize(),this.camera=t):t.isOrthographicCamera?(this.ray.origin.set(e.x,e.y,(t.near+t.far)/(t.near-t.far)).unproject(t),this.ray.direction.set(0,0,-1).transformDirection(t.matrixWorld),this.camera=t):console.error("THREE.Raycaster: Unsupported camera type: "+t.type)}setFromXRController(e){return ng.identity().extractRotation(e.matrixWorld),this.ray.origin.setFromMatrixPosition(e.matrixWorld),this.ray.direction.set(0,0,-1).applyMatrix4(ng),this}intersectObject(e,t=!0,r=[]){return Bh(e,this,r,t),r.sort(ig),r}intersectObjects(e,t=!0,r=[]){for(let o=0,l=e.length;o<l;o++)Bh(e[o],this,r,t);return r.sort(ig),r}}function ig(s,e){return s.distance-e.distance}function Bh(s,e,t,r){let o=!0;if(s.layers.test(e.layers)&&s.raycast(e,t)===!1&&(o=!1),o===!0&&r===!0){const l=s.children;for(let d=0,u=l.length;d<u;d++)Bh(l[d],e,t,!0)}}class rg{constructor(e=1,t=0,r=0){return this.radius=e,this.phi=t,this.theta=r,this}set(e,t,r){return this.radius=e,this.phi=t,this.theta=r,this}copy(e){return this.radius=e.radius,this.phi=e.phi,this.theta=e.theta,this}makeSafe(){return this.phi=Math.max(1e-6,Math.min(Math.PI-1e-6,this.phi)),this}setFromVector3(e){return this.setFromCartesianCoords(e.x,e.y,e.z)}setFromCartesianCoords(e,t,r){return this.radius=Math.sqrt(e*e+t*t+r*r),this.radius===0?(this.theta=0,this.phi=0):(this.theta=Math.atan2(e,r),this.phi=Math.acos(vn(t/this.radius,-1,1))),this}clone(){return new this.constructor().copy(this)}}class zb extends nb{constructor(e=10,t=10,r=4473924,o=8947848){r=new _t(r),o=new _t(o);const l=t/2,d=e/t,u=e/2,h=[],g=[];for(let y=0,M=0,E=-u;y<=t;y++,E+=d){h.push(-u,0,E,u,0,E),h.push(E,0,-u,E,0,u);const w=y===l?r:o;w.toArray(g,M),M+=3,w.toArray(g,M),M+=3,w.toArray(g,M),M+=3,w.toArray(g,M),M+=3}const v=new An;v.setAttribute("position",new nn(h,3)),v.setAttribute("color",new nn(g,3));const _=new fa({vertexColors:!0,toneMapped:!1});super(v,_),this.type="GridHelper"}dispose(){this.geometry.dispose(),this.material.dispose()}}class Bb extends ms{constructor(e,t=null){super(),this.object=e,this.domElement=t,this.enabled=!0,this.state=-1,this.keys={},this.mouseButtons={LEFT:null,MIDDLE:null,RIGHT:null},this.touches={ONE:null,TWO:null}}connect(){}disconnect(){}dispose(){}update(){}}typeof __THREE_DEVTOOLS__<"u"&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent("register",{detail:{revision:Yh}}));typeof window<"u"&&(window.__THREE__?console.warn("WARNING: Multiple instances of Three.js being imported."):window.__THREE__=Yh);const sg={type:"change"},lf={type:"start"},dx={type:"end"},oc=new Ac,og=new Lr,Hb=Math.cos(70*zy.DEG2RAD),ln=new V,Vn=2*Math.PI,kt={NONE:-1,ROTATE:0,DOLLY:1,PAN:2,TOUCH_ROTATE:3,TOUCH_PAN:4,TOUCH_DOLLY_PAN:5,TOUCH_DOLLY_ROTATE:6},$d=1e-6;class jb extends Bb{constructor(e,t=null){super(e,t),this.state=kt.NONE,this.enabled=!0,this.target=new V,this.cursor=new V,this.minDistance=0,this.maxDistance=1/0,this.minZoom=0,this.maxZoom=1/0,this.minTargetRadius=0,this.maxTargetRadius=1/0,this.minPolarAngle=0,this.maxPolarAngle=Math.PI,this.minAzimuthAngle=-1/0,this.maxAzimuthAngle=1/0,this.enableDamping=!1,this.dampingFactor=.05,this.enableZoom=!0,this.zoomSpeed=1,this.enableRotate=!0,this.rotateSpeed=1,this.enablePan=!0,this.panSpeed=1,this.screenSpacePanning=!0,this.keyPanSpeed=7,this.zoomToCursor=!1,this.autoRotate=!1,this.autoRotateSpeed=2,this.keys={LEFT:"ArrowLeft",UP:"ArrowUp",RIGHT:"ArrowRight",BOTTOM:"ArrowDown"},this.mouseButtons={LEFT:lo.ROTATE,MIDDLE:lo.DOLLY,RIGHT:lo.PAN},this.touches={ONE:so.ROTATE,TWO:so.DOLLY_PAN},this.target0=this.target.clone(),this.position0=this.object.position.clone(),this.zoom0=this.object.zoom,this._domElementKeyEvents=null,this._lastPosition=new V,this._lastQuaternion=new hs,this._lastTargetPosition=new V,this._quat=new hs().setFromUnitVectors(e.up,new V(0,1,0)),this._quatInverse=this._quat.clone().invert(),this._spherical=new rg,this._sphericalDelta=new rg,this._scale=1,this._panOffset=new V,this._rotateStart=new Ce,this._rotateEnd=new Ce,this._rotateDelta=new Ce,this._panStart=new Ce,this._panEnd=new Ce,this._panDelta=new Ce,this._dollyStart=new Ce,this._dollyEnd=new Ce,this._dollyDelta=new Ce,this._dollyDirection=new V,this._mouse=new Ce,this._performCursorZoom=!1,this._pointers=[],this._pointerPositions={},this._controlActive=!1,this._onPointerMove=Gb.bind(this),this._onPointerDown=Vb.bind(this),this._onPointerUp=Wb.bind(this),this._onContextMenu=Jb.bind(this),this._onMouseWheel=$b.bind(this),this._onKeyDown=qb.bind(this),this._onTouchStart=Kb.bind(this),this._onTouchMove=Zb.bind(this),this._onMouseDown=Xb.bind(this),this._onMouseMove=Yb.bind(this),this._interceptControlDown=Qb.bind(this),this._interceptControlUp=eT.bind(this),this.domElement!==null&&this.connect(),this.update()}connect(){this.domElement.addEventListener("pointerdown",this._onPointerDown),this.domElement.addEventListener("pointercancel",this._onPointerUp),this.domElement.addEventListener("contextmenu",this._onContextMenu),this.domElement.addEventListener("wheel",this._onMouseWheel,{passive:!1}),this.domElement.getRootNode().addEventListener("keydown",this._interceptControlDown,{passive:!0,capture:!0}),this.domElement.style.touchAction="none"}disconnect(){this.domElement.removeEventListener("pointerdown",this._onPointerDown),this.domElement.removeEventListener("pointermove",this._onPointerMove),this.domElement.removeEventListener("pointerup",this._onPointerUp),this.domElement.removeEventListener("pointercancel",this._onPointerUp),this.domElement.removeEventListener("wheel",this._onMouseWheel),this.domElement.removeEventListener("contextmenu",this._onContextMenu),this.stopListenToKeyEvents(),this.domElement.getRootNode().removeEventListener("keydown",this._interceptControlDown,{capture:!0}),this.domElement.style.touchAction="auto"}dispose(){this.disconnect()}getPolarAngle(){return this._spherical.phi}getAzimuthalAngle(){return this._spherical.theta}getDistance(){return this.object.position.distanceTo(this.target)}listenToKeyEvents(e){e.addEventListener("keydown",this._onKeyDown),this._domElementKeyEvents=e}stopListenToKeyEvents(){this._domElementKeyEvents!==null&&(this._domElementKeyEvents.removeEventListener("keydown",this._onKeyDown),this._domElementKeyEvents=null)}saveState(){this.target0.copy(this.target),this.position0.copy(this.object.position),this.zoom0=this.object.zoom}reset(){this.target.copy(this.target0),this.object.position.copy(this.position0),this.object.zoom=this.zoom0,this.object.updateProjectionMatrix(),this.dispatchEvent(sg),this.update(),this.state=kt.NONE}update(e=null){const t=this.object.position;ln.copy(t).sub(this.target),ln.applyQuaternion(this._quat),this._spherical.setFromVector3(ln),this.autoRotate&&this.state===kt.NONE&&this._rotateLeft(this._getAutoRotationAngle(e)),this.enableDamping?(this._spherical.theta+=this._sphericalDelta.theta*this.dampingFactor,this._spherical.phi+=this._sphericalDelta.phi*this.dampingFactor):(this._spherical.theta+=this._sphericalDelta.theta,this._spherical.phi+=this._sphericalDelta.phi);let r=this.minAzimuthAngle,o=this.maxAzimuthAngle;isFinite(r)&&isFinite(o)&&(r<-Math.PI?r+=Vn:r>Math.PI&&(r-=Vn),o<-Math.PI?o+=Vn:o>Math.PI&&(o-=Vn),r<=o?this._spherical.theta=Math.max(r,Math.min(o,this._spherical.theta)):this._spherical.theta=this._spherical.theta>(r+o)/2?Math.max(r,this._spherical.theta):Math.min(o,this._spherical.theta)),this._spherical.phi=Math.max(this.minPolarAngle,Math.min(this.maxPolarAngle,this._spherical.phi)),this._spherical.makeSafe(),this.enableDamping===!0?this.target.addScaledVector(this._panOffset,this.dampingFactor):this.target.add(this._panOffset),this.target.sub(this.cursor),this.target.clampLength(this.minTargetRadius,this.maxTargetRadius),this.target.add(this.cursor);let l=!1;if(this.zoomToCursor&&this._performCursorZoom||this.object.isOrthographicCamera)this._spherical.radius=this._clampDistance(this._spherical.radius);else{const d=this._spherical.radius;this._spherical.radius=this._clampDistance(this._spherical.radius*this._scale),l=d!=this._spherical.radius}if(ln.setFromSpherical(this._spherical),ln.applyQuaternion(this._quatInverse),t.copy(this.target).add(ln),this.object.lookAt(this.target),this.enableDamping===!0?(this._sphericalDelta.theta*=1-this.dampingFactor,this._sphericalDelta.phi*=1-this.dampingFactor,this._panOffset.multiplyScalar(1-this.dampingFactor)):(this._sphericalDelta.set(0,0,0),this._panOffset.set(0,0,0)),this.zoomToCursor&&this._performCursorZoom){let d=null;if(this.object.isPerspectiveCamera){const u=ln.length();d=this._clampDistance(u*this._scale);const h=u-d;this.object.position.addScaledVector(this._dollyDirection,h),this.object.updateMatrixWorld(),l=!!h}else if(this.object.isOrthographicCamera){const u=new V(this._mouse.x,this._mouse.y,0);u.unproject(this.object);const h=this.object.zoom;this.object.zoom=Math.max(this.minZoom,Math.min(this.maxZoom,this.object.zoom/this._scale)),this.object.updateProjectionMatrix(),l=h!==this.object.zoom;const g=new V(this._mouse.x,this._mouse.y,0);g.unproject(this.object),this.object.position.sub(g).add(u),this.object.updateMatrixWorld(),d=ln.length()}else console.warn("WARNING: OrbitControls.js encountered an unknown camera type - zoom to cursor disabled."),this.zoomToCursor=!1;d!==null&&(this.screenSpacePanning?this.target.set(0,0,-1).transformDirection(this.object.matrix).multiplyScalar(d).add(this.object.position):(oc.origin.copy(this.object.position),oc.direction.set(0,0,-1).transformDirection(this.object.matrix),Math.abs(this.object.up.dot(oc.direction))<Hb?this.object.lookAt(this.target):(og.setFromNormalAndCoplanarPoint(this.object.up,this.target),oc.intersectPlane(og,this.target))))}else if(this.object.isOrthographicCamera){const d=this.object.zoom;this.object.zoom=Math.max(this.minZoom,Math.min(this.maxZoom,this.object.zoom/this._scale)),d!==this.object.zoom&&(this.object.updateProjectionMatrix(),l=!0)}return this._scale=1,this._performCursorZoom=!1,l||this._lastPosition.distanceToSquared(this.object.position)>$d||8*(1-this._lastQuaternion.dot(this.object.quaternion))>$d||this._lastTargetPosition.distanceToSquared(this.target)>$d?(this.dispatchEvent(sg),this._lastPosition.copy(this.object.position),this._lastQuaternion.copy(this.object.quaternion),this._lastTargetPosition.copy(this.target),!0):!1}_getAutoRotationAngle(e){return e!==null?Vn/60*this.autoRotateSpeed*e:Vn/60/60*this.autoRotateSpeed}_getZoomScale(e){const t=Math.abs(e*.01);return Math.pow(.95,this.zoomSpeed*t)}_rotateLeft(e){this._sphericalDelta.theta-=e}_rotateUp(e){this._sphericalDelta.phi-=e}_panLeft(e,t){ln.setFromMatrixColumn(t,0),ln.multiplyScalar(-e),this._panOffset.add(ln)}_panUp(e,t){this.screenSpacePanning===!0?ln.setFromMatrixColumn(t,1):(ln.setFromMatrixColumn(t,0),ln.crossVectors(this.object.up,ln)),ln.multiplyScalar(e),this._panOffset.add(ln)}_pan(e,t){const r=this.domElement;if(this.object.isPerspectiveCamera){const o=this.object.position;ln.copy(o).sub(this.target);let l=ln.length();l*=Math.tan(this.object.fov/2*Math.PI/180),this._panLeft(2*e*l/r.clientHeight,this.object.matrix),this._panUp(2*t*l/r.clientHeight,this.object.matrix)}else this.object.isOrthographicCamera?(this._panLeft(e*(this.object.right-this.object.left)/this.object.zoom/r.clientWidth,this.object.matrix),this._panUp(t*(this.object.top-this.object.bottom)/this.object.zoom/r.clientHeight,this.object.matrix)):(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - pan disabled."),this.enablePan=!1)}_dollyOut(e){this.object.isPerspectiveCamera||this.object.isOrthographicCamera?this._scale/=e:(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - dolly/zoom disabled."),this.enableZoom=!1)}_dollyIn(e){this.object.isPerspectiveCamera||this.object.isOrthographicCamera?this._scale*=e:(console.warn("WARNING: OrbitControls.js encountered an unknown camera type - dolly/zoom disabled."),this.enableZoom=!1)}_updateZoomParameters(e,t){if(!this.zoomToCursor)return;this._performCursorZoom=!0;const r=this.domElement.getBoundingClientRect(),o=e-r.left,l=t-r.top,d=r.width,u=r.height;this._mouse.x=o/d*2-1,this._mouse.y=-(l/u)*2+1,this._dollyDirection.set(this._mouse.x,this._mouse.y,1).unproject(this.object).sub(this.object.position).normalize()}_clampDistance(e){return Math.max(this.minDistance,Math.min(this.maxDistance,e))}_handleMouseDownRotate(e){this._rotateStart.set(e.clientX,e.clientY)}_handleMouseDownDolly(e){this._updateZoomParameters(e.clientX,e.clientX),this._dollyStart.set(e.clientX,e.clientY)}_handleMouseDownPan(e){this._panStart.set(e.clientX,e.clientY)}_handleMouseMoveRotate(e){this._rotateEnd.set(e.clientX,e.clientY),this._rotateDelta.subVectors(this._rotateEnd,this._rotateStart).multiplyScalar(this.rotateSpeed);const t=this.domElement;this._rotateLeft(Vn*this._rotateDelta.x/t.clientHeight),this._rotateUp(Vn*this._rotateDelta.y/t.clientHeight),this._rotateStart.copy(this._rotateEnd),this.update()}_handleMouseMoveDolly(e){this._dollyEnd.set(e.clientX,e.clientY),this._dollyDelta.subVectors(this._dollyEnd,this._dollyStart),this._dollyDelta.y>0?this._dollyOut(this._getZoomScale(this._dollyDelta.y)):this._dollyDelta.y<0&&this._dollyIn(this._getZoomScale(this._dollyDelta.y)),this._dollyStart.copy(this._dollyEnd),this.update()}_handleMouseMovePan(e){this._panEnd.set(e.clientX,e.clientY),this._panDelta.subVectors(this._panEnd,this._panStart).multiplyScalar(this.panSpeed),this._pan(this._panDelta.x,this._panDelta.y),this._panStart.copy(this._panEnd),this.update()}_handleMouseWheel(e){this._updateZoomParameters(e.clientX,e.clientY),e.deltaY<0?this._dollyIn(this._getZoomScale(e.deltaY)):e.deltaY>0&&this._dollyOut(this._getZoomScale(e.deltaY)),this.update()}_handleKeyDown(e){let t=!1;switch(e.code){case this.keys.UP:e.ctrlKey||e.metaKey||e.shiftKey?this._rotateUp(Vn*this.rotateSpeed/this.domElement.clientHeight):this._pan(0,this.keyPanSpeed),t=!0;break;case this.keys.BOTTOM:e.ctrlKey||e.metaKey||e.shiftKey?this._rotateUp(-Vn*this.rotateSpeed/this.domElement.clientHeight):this._pan(0,-this.keyPanSpeed),t=!0;break;case this.keys.LEFT:e.ctrlKey||e.metaKey||e.shiftKey?this._rotateLeft(Vn*this.rotateSpeed/this.domElement.clientHeight):this._pan(this.keyPanSpeed,0),t=!0;break;case this.keys.RIGHT:e.ctrlKey||e.metaKey||e.shiftKey?this._rotateLeft(-Vn*this.rotateSpeed/this.domElement.clientHeight):this._pan(-this.keyPanSpeed,0),t=!0;break}t&&(e.preventDefault(),this.update())}_handleTouchStartRotate(e){if(this._pointers.length===1)this._rotateStart.set(e.pageX,e.pageY);else{const t=this._getSecondPointerPosition(e),r=.5*(e.pageX+t.x),o=.5*(e.pageY+t.y);this._rotateStart.set(r,o)}}_handleTouchStartPan(e){if(this._pointers.length===1)this._panStart.set(e.pageX,e.pageY);else{const t=this._getSecondPointerPosition(e),r=.5*(e.pageX+t.x),o=.5*(e.pageY+t.y);this._panStart.set(r,o)}}_handleTouchStartDolly(e){const t=this._getSecondPointerPosition(e),r=e.pageX-t.x,o=e.pageY-t.y,l=Math.sqrt(r*r+o*o);this._dollyStart.set(0,l)}_handleTouchStartDollyPan(e){this.enableZoom&&this._handleTouchStartDolly(e),this.enablePan&&this._handleTouchStartPan(e)}_handleTouchStartDollyRotate(e){this.enableZoom&&this._handleTouchStartDolly(e),this.enableRotate&&this._handleTouchStartRotate(e)}_handleTouchMoveRotate(e){if(this._pointers.length==1)this._rotateEnd.set(e.pageX,e.pageY);else{const r=this._getSecondPointerPosition(e),o=.5*(e.pageX+r.x),l=.5*(e.pageY+r.y);this._rotateEnd.set(o,l)}this._rotateDelta.subVectors(this._rotateEnd,this._rotateStart).multiplyScalar(this.rotateSpeed);const t=this.domElement;this._rotateLeft(Vn*this._rotateDelta.x/t.clientHeight),this._rotateUp(Vn*this._rotateDelta.y/t.clientHeight),this._rotateStart.copy(this._rotateEnd)}_handleTouchMovePan(e){if(this._pointers.length===1)this._panEnd.set(e.pageX,e.pageY);else{const t=this._getSecondPointerPosition(e),r=.5*(e.pageX+t.x),o=.5*(e.pageY+t.y);this._panEnd.set(r,o)}this._panDelta.subVectors(this._panEnd,this._panStart).multiplyScalar(this.panSpeed),this._pan(this._panDelta.x,this._panDelta.y),this._panStart.copy(this._panEnd)}_handleTouchMoveDolly(e){const t=this._getSecondPointerPosition(e),r=e.pageX-t.x,o=e.pageY-t.y,l=Math.sqrt(r*r+o*o);this._dollyEnd.set(0,l),this._dollyDelta.set(0,Math.pow(this._dollyEnd.y/this._dollyStart.y,this.zoomSpeed)),this._dollyOut(this._dollyDelta.y),this._dollyStart.copy(this._dollyEnd);const d=(e.pageX+t.x)*.5,u=(e.pageY+t.y)*.5;this._updateZoomParameters(d,u)}_handleTouchMoveDollyPan(e){this.enableZoom&&this._handleTouchMoveDolly(e),this.enablePan&&this._handleTouchMovePan(e)}_handleTouchMoveDollyRotate(e){this.enableZoom&&this._handleTouchMoveDolly(e),this.enableRotate&&this._handleTouchMoveRotate(e)}_addPointer(e){this._pointers.push(e.pointerId)}_removePointer(e){delete this._pointerPositions[e.pointerId];for(let t=0;t<this._pointers.length;t++)if(this._pointers[t]==e.pointerId){this._pointers.splice(t,1);return}}_isTrackingPointer(e){for(let t=0;t<this._pointers.length;t++)if(this._pointers[t]==e.pointerId)return!0;return!1}_trackPointer(e){let t=this._pointerPositions[e.pointerId];t===void 0&&(t=new Ce,this._pointerPositions[e.pointerId]=t),t.set(e.pageX,e.pageY)}_getSecondPointerPosition(e){const t=e.pointerId===this._pointers[0]?this._pointers[1]:this._pointers[0];return this._pointerPositions[t]}_customWheelEvent(e){const t=e.deltaMode,r={clientX:e.clientX,clientY:e.clientY,deltaY:e.deltaY};switch(t){case 1:r.deltaY*=16;break;case 2:r.deltaY*=100;break}return e.ctrlKey&&!this._controlActive&&(r.deltaY*=10),r}}function Vb(s){this.enabled!==!1&&(this._pointers.length===0&&(this.domElement.setPointerCapture(s.pointerId),this.domElement.addEventListener("pointermove",this._onPointerMove),this.domElement.addEventListener("pointerup",this._onPointerUp)),!this._isTrackingPointer(s)&&(this._addPointer(s),s.pointerType==="touch"?this._onTouchStart(s):this._onMouseDown(s)))}function Gb(s){this.enabled!==!1&&(s.pointerType==="touch"?this._onTouchMove(s):this._onMouseMove(s))}function Wb(s){switch(this._removePointer(s),this._pointers.length){case 0:this.domElement.releasePointerCapture(s.pointerId),this.domElement.removeEventListener("pointermove",this._onPointerMove),this.domElement.removeEventListener("pointerup",this._onPointerUp),this.dispatchEvent(dx),this.state=kt.NONE;break;case 1:const e=this._pointers[0],t=this._pointerPositions[e];this._onTouchStart({pointerId:e,pageX:t.x,pageY:t.y});break}}function Xb(s){let e;switch(s.button){case 0:e=this.mouseButtons.LEFT;break;case 1:e=this.mouseButtons.MIDDLE;break;case 2:e=this.mouseButtons.RIGHT;break;default:e=-1}switch(e){case lo.DOLLY:if(this.enableZoom===!1)return;this._handleMouseDownDolly(s),this.state=kt.DOLLY;break;case lo.ROTATE:if(s.ctrlKey||s.metaKey||s.shiftKey){if(this.enablePan===!1)return;this._handleMouseDownPan(s),this.state=kt.PAN}else{if(this.enableRotate===!1)return;this._handleMouseDownRotate(s),this.state=kt.ROTATE}break;case lo.PAN:if(s.ctrlKey||s.metaKey||s.shiftKey){if(this.enableRotate===!1)return;this._handleMouseDownRotate(s),this.state=kt.ROTATE}else{if(this.enablePan===!1)return;this._handleMouseDownPan(s),this.state=kt.PAN}break;default:this.state=kt.NONE}this.state!==kt.NONE&&this.dispatchEvent(lf)}function Yb(s){switch(this.state){case kt.ROTATE:if(this.enableRotate===!1)return;this._handleMouseMoveRotate(s);break;case kt.DOLLY:if(this.enableZoom===!1)return;this._handleMouseMoveDolly(s);break;case kt.PAN:if(this.enablePan===!1)return;this._handleMouseMovePan(s);break}}function $b(s){this.enabled===!1||this.enableZoom===!1||this.state!==kt.NONE||(s.preventDefault(),this.dispatchEvent(lf),this._handleMouseWheel(this._customWheelEvent(s)),this.dispatchEvent(dx))}function qb(s){this.enabled===!1||this.enablePan===!1||this._handleKeyDown(s)}function Kb(s){switch(this._trackPointer(s),this._pointers.length){case 1:switch(this.touches.ONE){case so.ROTATE:if(this.enableRotate===!1)return;this._handleTouchStartRotate(s),this.state=kt.TOUCH_ROTATE;break;case so.PAN:if(this.enablePan===!1)return;this._handleTouchStartPan(s),this.state=kt.TOUCH_PAN;break;default:this.state=kt.NONE}break;case 2:switch(this.touches.TWO){case so.DOLLY_PAN:if(this.enableZoom===!1&&this.enablePan===!1)return;this._handleTouchStartDollyPan(s),this.state=kt.TOUCH_DOLLY_PAN;break;case so.DOLLY_ROTATE:if(this.enableZoom===!1&&this.enableRotate===!1)return;this._handleTouchStartDollyRotate(s),this.state=kt.TOUCH_DOLLY_ROTATE;break;default:this.state=kt.NONE}break;default:this.state=kt.NONE}this.state!==kt.NONE&&this.dispatchEvent(lf)}function Zb(s){switch(this._trackPointer(s),this.state){case kt.TOUCH_ROTATE:if(this.enableRotate===!1)return;this._handleTouchMoveRotate(s),this.update();break;case kt.TOUCH_PAN:if(this.enablePan===!1)return;this._handleTouchMovePan(s),this.update();break;case kt.TOUCH_DOLLY_PAN:if(this.enableZoom===!1&&this.enablePan===!1)return;this._handleTouchMoveDollyPan(s),this.update();break;case kt.TOUCH_DOLLY_ROTATE:if(this.enableZoom===!1&&this.enableRotate===!1)return;this._handleTouchMoveDollyRotate(s),this.update();break;default:this.state=kt.NONE}}function Jb(s){this.enabled!==!1&&s.preventDefault()}function Qb(s){s.key==="Control"&&(this._controlActive=!0,this.domElement.getRootNode().addEventListener("keyup",this._interceptControlUp,{passive:!0,capture:!0}))}function eT(s){s.key==="Control"&&(this._controlActive=!1,this.domElement.getRootNode().removeEventListener("keyup",this._interceptControlUp,{passive:!0,capture:!0}))}const ua=(s,e,t=0)=>[s,t,-e];function da(s,e="#38bdf8",t="rgba(5,8,13,0.78)"){const r=document.createElement("canvas");r.width=256,r.height=64;const o=r.getContext("2d");o.fillStyle=t,o.beginPath(),o.roundRect(6,8,244,48,10),o.fill(),o.strokeStyle=e,o.lineWidth=3,o.stroke(),o.font="bold 26px Inter, sans-serif",o.fillStyle=e,o.textAlign="center",o.textBaseline="middle",o.fillText(s,128,33);const l=new ib(r);l.needsUpdate=!0;const d=new ex({map:l,transparent:!0,depthTest:!1}),u=new tb(d);return u.scale.set(2.4,.6,1),u}function tT(s){const e=new ui;e.userData={robotId:s};const t=new Zt({color:1450030,metalness:.65,roughness:.35}),r=new vt(new Gt(.95,.24,.68),t);r.position.y=.2,r.castShadow=!0,r.receiveShadow=!0,e.add(r);const o=new Zt({color:2241095,metalness:.5,roughness:.4}),l=new vt(new Gt(.84,.08,.58),o);l.position.y=.35,l.castShadow=!0,e.add(l);const d=new Zt({color:55551,emissive:55551,emissiveIntensity:1.5,roughness:.2}),u=new vt(new Gt(.98,.045,.71),d);u.position.y=.26,u.name="ledStrip",e.add(u);const h=new vt(new Gt(.06,.08,.42),new Zt({color:14742270,emissive:3718648,emissiveIntensity:1.8}));h.position.set(.47,.29,0),e.add(h);const g=new va(.11,.11,.09,14);g.rotateX(Math.PI/2);const v=new Zt({color:988970,roughness:.85,metalness:.1}),_=[[.28,.36],[.28,-.36],[-.28,.36],[-.28,-.36]];for(const[p,N]of _){const C=new vt(g,v);C.position.set(p,.11,N),C.castShadow=!0,e.add(C)}const y=new vt(new va(.09,.11,.11,16),new Zt({color:959977,emissive:165063,emissiveIntensity:.9,metalness:.8,roughness:.15}));y.position.set(.26,.44,0),e.add(y);const M=new Zt({color:14261074,roughness:.72,metalness:.05}),E=new vt(new Gt(.54,.38,.46),M);E.position.set(-.08,.58,0),E.castShadow=!0,E.visible=!1,E.name="cargoBox";const w=new vt(new Gt(.55,.05,.12),new Zt({color:3718648,roughness:.4}));w.position.set(0,.18,0),E.add(w),e.add(E);const S=new vt(new Ma(.62,.72,32),new Or({color:55551,side:Zn,transparent:!0,opacity:.22}));return S.rotation.x=-Math.PI/2,S.position.y=.02,S.name="selectRing",e.add(S),e}function mc(s,e,t=3.2,r=1.1){const o=new ui;o.position.set(s,0,e);const l=new Zt({color:2504009,metalness:.72,roughness:.35}),d=new Zt({color:959977,metalness:.45,roughness:.45}),u=[11828292,9265976,3900150,4674921,165063,14251782],h=2.8;for(const v of[-t/2,t/2])for(const _ of[-r/2,r/2]){const y=new vt(new Gt(.09,h,.09),l);y.position.set(v,h/2,_),y.castShadow=!0,y.receiveShadow=!0,o.add(y)}return[.22,1.12,2.02].forEach((v,_)=>{const y=new vt(new Gt(t+.06,.07,r+.06),d);y.position.y=v,y.castShadow=!0,y.receiveShadow=!0,o.add(y);for(let M=0;M<2;M++){const E=-t/4+M*(t/2),w=new vt(new Gt(1.15,.08,.9),new Zt({color:7031855,roughness:.9}));w.position.set(E,v+.08,0),o.add(w);const S=Math.abs(Math.floor(s*7+e*13+_*3+M*5));if(S%5!==0){const p=.42+S%3*.1,N=new vt(new Gt(.95,p,.72),new Zt({color:u[S%u.length],roughness:.65,metalness:.1}));N.position.set(E,v+.12+p/2,0),N.castShadow=!0,N.receiveShadow=!0,o.add(N)}}}),o}function nT(s){const e=new ui,t=s.nodes.map(T=>T.pose.x),r=s.nodes.map(T=>T.pose.y),o=Math.min(...t)-3.5,l=Math.max(...t)+3.5,d=Math.min(...r)-3.2,u=Math.max(...r)+3.2,h=l-o,g=u-d,v=(o+l)/2,_=-(d+u)/2,y=new vt(new fs(h,g),new Zt({color:725532,roughness:.88,metalness:.12}));y.rotation.x=-Math.PI/2,y.position.set(v,0,_),y.receiveShadow=!0,e.add(y);const M=new zb(Math.max(h,g)+2,Math.round(Math.max(h,g)+2),1454412,991027);M.position.set(v,.006,_),e.add(M);const E=new Zt({color:923430,roughness:.65,metalness:.45,transparent:!0,opacity:.55}),w=new vt(new Gt(h,3.2,.2),E);w.position.set(v,1.6,_-g/2),e.add(w);const S=new vt(new Gt(.2,3.2,g),E);S.position.set(v-h/2,1.6,_),e.add(S);const p=new vt(new Gt(.2,3.2,g),E);p.position.set(v+h/2,1.6,_),e.add(p);const N=new Map(s.nodes.map(T=>[T.id,T])),C=new Or({color:1981023});for(const T of s.edges){const B=N.get(T.start_node),O=N.get(T.end_node);if(!B||!O)continue;const I=O.pose.x-B.pose.x,U=O.pose.y-B.pose.y,P=Math.hypot(I,U),b=new vt(new fs(P,.62),C);b.rotation.x=-Math.PI/2,b.rotation.z=Math.atan2(U,I),b.position.set((B.pose.x+O.pose.x)/2,.012,-(B.pose.y+O.pose.y)/2),e.add(b)}for(const T of s.zones){if(!T.polygon||T.polygon.length<3)continue;const B=new ox;T.polygon.forEach(([P,b],z)=>{z===0?B.moveTo(P,b):B.lineTo(P,b)}),B.closePath();const O=new af(B);O.rotateX(-Math.PI/2);const I=T.zone_type==="speed_limit"?16096779:T.zone_type==="keep_out"?15680580:10033947,U=new vt(O,new Or({color:I,transparent:!0,opacity:T.active?.14:.04,side:Zn}));U.position.y=.018,e.add(U)}for(const T of s.assets){const[B,,O]=ua(T.pose.x,T.pose.y);if(T.asset_type==="pick_station"){const I=new vt(new Gt(1.7,.06,1.5),new Zt({color:805486,emissive:165063,emissiveIntensity:.45}));I.position.set(B,.03,O),e.add(I);const U=new vt(new Gt(.18,1.6,.18),new Zt({color:55551,emissive:55551,emissiveIntensity:.6}));U.position.set(B-.72,.8,O-.62),e.add(U);const P=da(T.parent_node.toUpperCase(),"#38bdf8");P.position.set(B,1.9,O),e.add(P)}else if(T.asset_type==="drop_station"){const I=new vt(new Gt(1.8,.07,1.6),new Zt({color:413243,emissive:1096065,emissiveIntensity:.5}));I.position.set(B,.035,O),e.add(I);const U=new vt(new Gt(.22,2.2,1.7),new Zt({color:1976635,metalness:.6,roughness:.35}));U.position.set(B+.95,1.1,O),e.add(U);const P=da(T.parent_node.toUpperCase(),"#34d399");P.position.set(B,2.1,O),e.add(P)}else if(T.asset_type==="charging_station"){const I=new vt(new va(.75,.82,.08,24),new Zt({color:7877903,emissive:16096779,emissiveIntensity:.65}));I.position.set(B,.04,O),e.add(I);const U=new vt(new Gt(.35,1.35,.35),new Zt({color:1976635,metalness:.7,roughness:.3}));U.position.set(B,.68,O+(O<0?-.9:.9)),U.castShadow=!0,e.add(U);const P=new vt(new Gt(.18,.35,.4),new Zt({color:16498468,emissive:16096779,emissiveIntensity:1.4}));P.position.set(B,1,O+(O<0?-.9:.9)),e.add(P);const b=da("CHG","#fbbf24");b.scale.set(1.5,.42,1),b.position.set(B,1.75,O+(O<0?-.9:.9)),e.add(b)}}if(s.name==="warehouse-ai-2"){const T=[4,0,-4],B=[-7.5,-2.5,2.5,7.5];for(const I of T)for(const U of B)I===4&&U===-2.5||e.add(mc(U,-I,3,1.05));const O=[["AISLE A",-10,-7.2],["AISLE B",-10,-3.2],["AISLE C",-10,.8],["AISLE D",-10,4.8]];for(const[I,U,P]of O){const b=da(I,"#94a3b8","rgba(10,16,25,0.65)");b.scale.set(2,.48,1),b.position.set(U,.45,P),e.add(b)}}else for(const T of[-2.5,2.5])e.add(mc(T,-1.5,2.6,.85)),e.add(mc(T,1.5,2.6,.85));return e}function iT(){const s=Oe.useRef(null),[e,t]=Oe.useState([]),r=Le(p=>p.state),o=Le(p=>p.selectedRobotId),l=Le(p=>p.cameraMode),d=Le(p=>p.showRoutes),u=Le(p=>p.showLabels),h=Le(p=>p.showCollisions),g=Le(p=>p.showHeatmap),v=Le(p=>p.resetCameraSignal),_=Le(p=>p.compareResult),y=Le(p=>p.replayMode),M=Le(p=>p.replayFrame),E=Le(p=>p.selectRobot);Oe.useEffect(()=>{u||t([])},[u]);const w=y&&M&&r?{...r,robots:r.robots.map(p=>{const N=M.robots.find(C=>C.robot_id===p.robot_id);return N?{...p,pose:N.pose,status:N.status,at_node:N.at_node,battery_pct:N.battery_pct,carried_sku:N.carried_sku,destination:N.destination}:p})}:r,S=Oe.useRef(null);return Oe.useEffect(()=>{S.current&&(S.current.latestState=w,S.current.latestFlags={showRoutes:d,showLabels:u,showCollisions:h,showHeatmap:g,selectedRobotId:o,cameraMode:l})},[w,d,u,h,g,o,l]),Oe.useEffect(()=>{const p=S.current;p&&(l==="top"?(p.camera.position.set(0,32,.01),p.controls.target.set(0,0,0),p.controls.update()):l==="perspective"&&(p.camera.position.set(0,17.5,22.5),p.controls.target.set(0,0,0),p.controls.update()))},[l,v]),Oe.useEffect(()=>{const p=s.current;if(!p)return;const N=new Qw;N.background=new _t(329741),N.fog=new rf(329741,.014);const C=new li(46,p.clientWidth/Math.max(1,p.clientHeight),.2,160);C.position.set(0,17.5,22.5);const T=new Jw({antialias:!0,powerPreference:"high-performance"});T.setPixelRatio(Math.min(window.devicePixelRatio,2)),T.setSize(p.clientWidth,p.clientHeight),T.shadowMap.enabled=!0,T.shadowMap.type=Mg,T.toneMapping=wg,T.toneMappingExposure=1.15,p.appendChild(T.domElement);const B=new jb(C,T.domElement);B.enableDamping=!0,B.dampingFactor=.07,B.maxPolarAngle=Math.PI/2-.05,B.minDistance=4,B.maxDistance=58;const O=new Ub(9684477,988970,.9);N.add(O);const I=new tg(15792639,1.4);I.position.set(16,26,18),I.castShadow=!0,I.shadow.mapSize.set(2048,2048),I.shadow.camera.left=-22,I.shadow.camera.right=22,I.shadow.camera.top=18,I.shadow.camera.bottom=-18,I.shadow.bias=-5e-4,N.add(I);const U=new tg(55551,.45);U.position.set(-18,12,-16),N.add(U);const P=new ui,b=new ui,z=new ui,ee=new ui;N.add(z,P,b,ee);const q={scene:N,camera:C,renderer:T,controls:B,facilityGroup:null,facilityName:"",robots:new Map,routeGroup:P,obstacleGroup:b,heatGroup:z,collisionGroup:ee,latestState:Le.getState().state,latestFlags:{showRoutes:Le.getState().showRoutes,showLabels:Le.getState().showLabels,showCollisions:Le.getState().showCollisions,showHeatmap:Le.getState().showHeatmap,selectedRobotId:Le.getState().selectedRobotId,cameraMode:Le.getState().cameraMode}};S.current=q;const le=new Fb,he=new Ce,se=Re=>{var fe,Ae;const Z=T.domElement.getBoundingClientRect();he.x=(Re.clientX-Z.left)/Z.width*2-1,he.y=-((Re.clientY-Z.top)/Z.height)*2+1,le.setFromCamera(he,C);const ce=[];q.robots.forEach(be=>ce.push(be.group));const ge=le.intersectObjects(ce,!0);if(ge.length>0){let be=ge[0].object;for(;be&&!((fe=be.userData)!=null&&fe.robotId);)be=be.parent;(Ae=be==null?void 0:be.userData)!=null&&Ae.robotId&&E(be.userData.robotId)}};T.domElement.addEventListener("pointerdown",se);const ue=()=>{if(!p)return;const Re=p.clientWidth,Z=Math.max(1,p.clientHeight);C.aspect=Re/Z,C.updateProjectionMatrix(),T.setSize(Re,Z)},j=new ResizeObserver(ue);j.observe(p);let de=0,oe=0;const F=new V,re=Re=>{de=requestAnimationFrame(re);const Z=q.latestState,ce=q.latestFlags;if(Z){for(const ge of Z.robots){const fe=q.robots.get(ge.robot_id);if(!fe)continue;const[Ae,,be]=ua(ge.pose.x,ge.pose.y);fe.target.set(Ae,0,be),fe.group.position.lerp(fe.target,.22);let We=ge.pose.theta-fe.curYaw;for(;We>Math.PI;)We-=Math.PI*2;for(;We<-Math.PI;)We+=Math.PI*2;fe.curYaw+=We*.22,fe.group.rotation.y=fe.curYaw;const wt=Qi[ge.status]??"#00d8ff",gt=fe.group.getObjectByName("ledStrip");if(gt){const qt=gt.material;qt.color.set(wt),qt.emissive.set(wt)}const Lt=fe.group.getObjectByName("cargoBox");Lt&&(Lt.visible=ge.status==="TRANSPORTING"||ge.status==="DELIVERING"||ge.load_kg>0);const X=fe.group.getObjectByName("selectRing");if(X){const qt=ce.selectedRobotId===ge.robot_id,pt=X.material;pt.color.set(qt?55551:wt),pt.opacity=qt?.85:ge.status==="EMERGENCY_STOP"?.75:.2;const ht=qt?1.15+Math.sin(Re*.006)*.1:1;X.scale.set(ht,ht,1)}}if(ce.cameraMode==="follow"&&ce.selectedRobotId){const ge=q.robots.get(ce.selectedRobotId);if(ge){const fe=ge.group.position;B.target.lerp(new V(fe.x,.5,fe.z),.12)}}}if(B.update(),T.render(N,C),Z&&ce.showLabels&&Re-oe>66){oe=Re;const ge=p.clientWidth,fe=p.clientHeight,Ae=[];for(const be of Z.robots){const We=q.robots.get(be.robot_id);if(!We)continue;F.set(We.group.position.x,1.15,We.group.position.z),F.project(C);const wt=F.z<1&&F.x>=-1.05&&F.x<=1.05&&F.y>=-1.05&&F.y<=1.05;Ae.push({id:be.robot_id,x:(F.x*.5+.5)*ge,y:(-F.y*.5+.5)*fe,status:be.status,battery:Math.round(be.battery_pct),selected:ce.selectedRobotId===be.robot_id,visible:wt,carried:be.carried_sku})}t(Ae)}else ce.showLabels};return de=requestAnimationFrame(re),()=>{cancelAnimationFrame(de),j.disconnect(),T.domElement.removeEventListener("pointerdown",se),B.dispose(),T.dispose(),T.domElement.parentNode===p&&p.removeChild(T.domElement),S.current=null}},[E]),Oe.useEffect(()=>{const p=S.current;if(!p||!(r!=null&&r.facility)||p.facilityName===r.facility.name&&p.facilityGroup)return;p.facilityGroup&&p.scene.remove(p.facilityGroup);const N=nT(r.facility);p.scene.add(N),p.facilityGroup=N,p.facilityName=r.facility.name},[r==null?void 0:r.facility]),Oe.useEffect(()=>{const p=S.current;if(!p||!r)return;const N=new Set(r.robots.map(C=>C.robot_id));for(const[C,T]of p.robots)N.has(C)||(p.scene.remove(T.group),p.robots.delete(C));for(const C of r.robots)if(!p.robots.has(C.robot_id)){const T=tT(C.robot_id),[B,,O]=ua(C.pose.x,C.pose.y);T.position.set(B,0,O),T.rotation.y=C.pose.theta,p.scene.add(T),p.robots.set(C.robot_id,{group:T,target:new V(B,0,O),targetYaw:C.pose.theta,curYaw:C.pose.theta})}if(p.routeGroup.clear(),d)for(const C of r.robots){const T=new _t(Qi[C.status]??"#00d8ff");if(C.planned_points.length>=2){const B=C.planned_points.map(([U,P])=>new V(U,.08,-P)),O=new An().setFromPoints(B),I=new pc(O,new fa({color:T,transparent:!0,opacity:o===C.robot_id?1:.65}));p.routeGroup.add(I)}if(C.actual_trail.length>=2){const B=C.actual_trail.map(([U,P])=>new V(U,.04,-P)),O=new An().setFromPoints(B),I=new pc(O,new fa({color:3718648,transparent:!0,opacity:.25}));p.routeGroup.add(I)}}p.obstacleGroup.clear();for(const C of r.obstacles){if(!C.active)continue;const T=new ui,[B,,O]=ua(C.x,C.y);T.position.set(B,0,O);const I=new vt(new Gt(C.radius*1.1,.65,C.radius*.7),new Zt({color:16347926,emissive:15357964,emissiveIntensity:.45,roughness:.4}));I.position.y=.32,I.castShadow=!0,T.add(I);const U=new vt(new Ma(C.radius*.85,C.radius,28),new Or({color:15680580,side:Zn,transparent:!0,opacity:.55}));U.rotation.x=-Math.PI/2,U.position.y=.03,T.add(U);const P=da("OBSTACLE","#fb923c");P.scale.set(1.7,.42,1),P.position.y=1.15,T.add(P),p.obstacleGroup.add(T)}if(p.heatGroup.clear(),g&&r.analytics.edge_heat){const C=new Map(r.facility.nodes.map(I=>[I.id,I])),T=new Map(r.facility.edges.map(I=>[I.id,I])),B=Object.values(r.analytics.edge_heat),O=Math.max(1,...B);for(const[I,U]of Object.entries(r.analytics.edge_heat)){const P=T.get(I);if(!P)continue;const b=C.get(P.start_node),z=C.get(P.end_node);if(!b||!z)continue;const ee=Math.min(1,U/O),q=z.pose.x-b.pose.x,le=z.pose.y-b.pose.y,he=Math.hypot(q,le),se=ee>.65?15680580:ee>.35?16096779:440020,ue=new vt(new fs(he,.72),new Or({color:se,transparent:!0,opacity:.1+ee*.28}));ue.rotation.x=-Math.PI/2,ue.rotation.z=Math.atan2(le,q),ue.position.set((b.pose.x+z.pose.x)/2,.02,-(b.pose.y+z.pose.y)/2),p.heatGroup.add(ue)}}if(p.collisionGroup.clear(),h)for(const C of r.events.collisions.slice(0,8)){const[T,,B]=ua(C.x,C.y),O=new vt(new Ma(.45,.7,24),new Or({color:C.severity==="collision_alert"?15680580:16436245,side:Zn,transparent:!0,opacity:.65}));O.rotation.x=-Math.PI/2,O.position.set(T,.05,B),p.collisionGroup.add(O)}if(_){const C=new Map(r.facility.nodes.map(B=>[B.id,B])),T=[["dijkstra",9741240,.14],["astar",55551,.19],["congestion_astar",1096065,.24]];for(const[B,O,I]of T){const U=_.results[B];if(!(U!=null&&U.found)||U.node_ids.length<2)continue;const P=U.node_ids.map(b=>C.get(b)).filter(b=>!!b).map(b=>new V(b.pose.x,I,-b.pose.y));if(P.length>=2){const b=new pc(new An().setFromPoints(P),new fa({color:O,transparent:!0,opacity:.9}));p.routeGroup.add(b)}}}if(r.custom_shelves&&r.custom_shelves.length>0)for(const C of r.custom_shelves)p.obstacleGroup.add(mc(C.x,-C.y,1.8,1))},[r,d,h,g,o,_]),m.jsx("div",{ref:s,className:"relative h-full w-full overflow-hidden bg-[#05080d]",children:u&&e.map(p=>p.visible&&m.jsxs("div",{className:"robot-label-chip absolute",style:{left:`${p.x}px`,top:`${p.y}px`,borderColor:p.selected?"#00d8ff":Qi[p.status]??"#38bdf8"},children:[m.jsx("span",{className:"font-semibold text-cyan-200",children:p.id}),m.jsxs("span",{className:"ml-1.5 text-[9px] text-slate-300",children:[p.battery,"%"]}),m.jsx("div",{className:"text-[8px] uppercase tracking-wider",style:{color:Qi[p.status]??"#94a3b8"},children:p.status.replace("_"," ")})]},p.id))})}const ag=[{id:"overview",label:"Overview",icon:__},{id:"fleet",label:"Fleet",icon:jh},{id:"tasks",label:"Tasks",icon:f_},{id:"oms",label:"OMS",icon:A_},{id:"inventory",label:"Stock",icon:M_},{id:"routing",label:"Routing",icon:gg},{id:"coordination",label:"Coord",icon:hg},{id:"maintenance",label:"Health",icon:_g},{id:"optimize",label:"Optim",icon:Xh},{id:"analytics",label:"Stats",icon:l_},{id:"twin",label:"Replay",icon:fg},{id:"assistant",label:"Assist",icon:y_},{id:"scenarios",label:"Scen",icon:x_},{id:"builder",label:"Build",icon:C_}];function rT(){var v;const s=Le(_=>_.activeTab),e=Le(_=>_.drawerOpen),t=Le(_=>_.state),r=Le(_=>_.replayMode),o=Le(_=>_.replayFrame),l=Le(_=>_.toast),d=Le(_=>_.setActiveTab),u=Le(_=>_.setDrawerOpen),h=Le(_=>_.setState),g=Le(_=>_.setConnected);return Oe.useEffect(()=>{let _=!0,y=0;const M=async()=>{try{const E=await nt.getState();_&&h(E)}catch(E){_&&g(!1,E instanceof Error?E.message:"Disconnected")}finally{_&&(y=window.setTimeout(M,350))}};return M(),()=>{_=!1,window.clearTimeout(y)}},[h,g]),m.jsxs("div",{className:"flex h-[calc(100vh-1.5rem)] w-screen flex-col overflow-hidden bg-[#05080d] text-slate-100",children:[m.jsx(J_,{}),m.jsxs("div",{className:"relative flex flex-1 overflow-hidden",children:[m.jsx("nav",{className:"glass-panel scrollbar-thin z-20 flex w-14 shrink-0 flex-col items-center gap-0.5 overflow-y-auto border-r border-cyan-500/15 py-1.5",children:ag.map(_=>{const y=_.icon,M=s===_.id&&e;return m.jsxs("button",{type:"button",onClick:()=>d(_.id),title:_.label,className:`flex w-11 shrink-0 flex-col items-center gap-0.5 rounded-lg py-1 text-[8px] transition ${M?"bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50":"text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"}`,children:[m.jsx(y,{className:"h-3.5 w-3.5"}),m.jsx("span",{className:"truncate",children:_.label})]},_.id)})}),m.jsxs("main",{className:"relative flex-1 overflow-hidden",children:[m.jsx(iT,{}),r&&o&&m.jsxs("div",{className:"glass-panel absolute left-1/2 top-3 z-30 -translate-x-1/2 rounded-full border border-amber-400/60 bg-amber-950/70 px-4 py-1 font-mono text-[11px] font-semibold text-amber-200",children:["REPLAY MODE · t=",o.sim_time,"s"]}),m.jsx("div",{className:"glass-panel pointer-events-none absolute bottom-3 left-3 hidden flex-wrap items-center gap-2 rounded-lg px-3 py-1.5 text-[10px] md:flex",children:["NAVIGATING","TRANSPORTING","PICKING","DELIVERING","CHARGING","IDLE","EMERGENCY_STOP"].map(_=>m.jsxs("span",{className:"flex items-center gap-1 font-mono text-slate-300",children:[m.jsx("span",{className:"h-2 w-2 rounded-full",style:{backgroundColor:Qi[_]}}),_.replace("_"," ")]},_))}),t&&m.jsxs("div",{className:"glass-panel pointer-events-none absolute bottom-3 right-3 flex items-center gap-3 rounded-lg px-3 py-1.5 font-mono text-[11px]",children:[m.jsxs("span",{className:"text-slate-400",children:["AMRs ",m.jsxs("strong",{className:"text-cyan-300",children:[t.overview.active_robots,"/",t.overview.total_robots]})]}),m.jsxs("span",{className:"text-slate-400",children:["Done ",m.jsx("strong",{className:"text-emerald-300",children:t.overview.completed_tasks})]}),m.jsxs("span",{className:"text-slate-400",children:["Eff ",m.jsxs("strong",{className:"text-cyan-200",children:[t.overview.warehouse_efficiency_pct,"%"]})]}),m.jsx("span",{className:"rounded bg-cyan-500/15 px-1.5 py-0.5 text-[10px] text-cyan-300",children:t.algorithm})]}),l&&m.jsx("div",{className:"glass-panel absolute left-1/2 top-12 z-30 -translate-x-1/2 rounded-full border border-cyan-400/50 px-4 py-1.5 text-xs font-medium text-cyan-100 shadow-lg",children:l})]}),m.jsxs("aside",{className:`glass-panel z-20 flex shrink-0 flex-col border-l border-cyan-500/20 transition-all duration-200 ${e?"w-[345px] xl:w-[375px]":"w-0 overflow-hidden border-l-0"}`,children:[m.jsxs("div",{className:"flex h-10 shrink-0 items-center justify-between border-b border-slate-800/90 px-3",children:[m.jsx("span",{className:"text-xs font-bold uppercase tracking-wider text-cyan-300",children:(v=ag.find(_=>_.id===s))==null?void 0:v.label}),m.jsx("button",{type:"button",onClick:()=>u(!1),className:"rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-cyan-200",title:"Collapse drawer",children:m.jsx(u_,{className:"h-4 w-4"})})]}),m.jsxs("div",{className:"scrollbar-thin flex-1 overflow-y-auto p-3",children:[s==="overview"&&m.jsx(W_,{}),s==="fleet"&&m.jsx(B_,{}),s==="tasks"&&m.jsx(K_,{}),s==="oms"&&m.jsx(G_,{}),s==="inventory"&&m.jsx(H_,{}),s==="routing"&&m.jsx(Y_,{}),s==="coordination"&&m.jsx(z_,{}),s==="maintenance"&&m.jsx(j_,{}),s==="optimize"&&m.jsx(V_,{}),s==="analytics"&&m.jsx(U_,{}),s==="twin"&&m.jsx(q_,{}),s==="assistant"&&m.jsx(k_,{}),s==="scenarios"&&m.jsx($_,{}),s==="builder"&&m.jsx(F_,{})]})]}),!e&&m.jsxs("button",{type:"button",onClick:()=>u(!0),className:"glass-panel absolute right-3 top-3 z-20 flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs text-cyan-200 hover:border-cyan-400/60",children:[m.jsx(c_,{className:"h-3.5 w-3.5"})," Panel"]})]})]})}class sT extends ha.Component{constructor(){super(...arguments);Pm(this,"state",{hasError:!1,message:""})}static getDerivedStateFromError(t){return{hasError:!0,message:t.message}}componentDidCatch(t){console.error("Digital Twin UI error boundary caught:",t)}render(){return this.state.hasError?m.jsx("div",{className:"flex h-screen w-screen items-center justify-center bg-[#05080d] p-6 text-center text-slate-200",children:m.jsxs("div",{className:"max-w-md rounded-xl border border-rose-500/40 bg-[#0b111a] p-6",children:[m.jsx("h1",{className:"text-lg font-bold text-rose-300",children:"Digital Twin Interface Recovery"}),m.jsx("p",{className:"mt-2 font-mono text-xs text-slate-400",children:this.state.message}),m.jsx("button",{type:"button",onClick:()=>this.setState({hasError:!1,message:""}),className:"mt-4 rounded bg-cyan-500/25 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/35",children:"Reload View"})]})}):this.props.children}}t_.createRoot(document.getElementById("root")).render(m.jsx(ha.StrictMode,{children:m.jsx(sT,{children:m.jsx(rT,{})})}));
