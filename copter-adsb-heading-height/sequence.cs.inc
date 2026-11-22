                if(stage==0) { Activate(view,first); stage=1; return; }
                if(++tick<5) return;
                tick=0;
                if(stage==1) { Activate(view,second); stage=2; return; }
                var pass=stage-2;
                Snapshot(passes[pass]);
                if(++pass==passes.Length) { timer.Stop(); form.Close(); }
                else { Adjust(passes[pass]); stage++; }
