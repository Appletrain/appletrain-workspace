package probe.a;

import com.mojang.serialization.Codec;
import com.mojang.serialization.codecs.RecordCodecBuilder;

public record ObserverView(int count, String current, long until) {
    static final ObserverView EMPTY = new ObserverView(0, "", 0);
    static final Codec<ObserverView> CODEC = RecordCodecBuilder.create(i -> i.group(
            Codec.INT.fieldOf("count").forGetter(ObserverView::count),
            Codec.STRING.fieldOf("current").forGetter(ObserverView::current),
            Codec.LONG.fieldOf("until").forGetter(ObserverView::until)
    ).apply(i, ObserverView::new));
}
