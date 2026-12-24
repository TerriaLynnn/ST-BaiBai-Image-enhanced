import { ref, watch } from 'vue';

/** 只滚动卡片列表，不滚动宿主页面或外层设置面板。 */
export function useArtistNavigation(open: () => boolean, currentId: () => string) {
  const area = ref<HTMLElement | null>(null);
  watch([open, area], ([visible, list]) => {
    if (!visible || !list) return;
    const id = currentId();
    const card = id && Array.from(list.querySelectorAll<HTMLElement>('[data-artist-id]'))
      .find(el => el.dataset.artistId === id);
    if (!card) {
      list.scrollTop = 0;
      return;
    }
    list.scrollTop += card.getBoundingClientRect().top - list.getBoundingClientRect().top
      - (list.clientHeight - card.offsetHeight) / 2;
  }, { flush: 'post' });
  return area;
}
