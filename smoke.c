#define BP_COLS 120
#define BP_LOGS 14
struct bp { char logs[BP_LOGS][32]; unsigned log_row; int frozen; };
static struct bp core;
static struct bp *visible = &core;
static char b[BP_COLS];
static void line(unsigned r, const char *s, unsigned c) { (void)r; (void)s; (void)c; }
static void probe(void)
{
  {
    const char *src=0;
    unsigned start=(visible->log_row+1)%BP_LOGS,i;
    for(i=0;i<BP_LOGS;++i){
      const char *l=visible->logs[(start+i)%BP_LOGS],*q;
      for(q=l;*q;++q){if(q[0]=='i'&&q[1]=='n'&&q[2]=='s'&&q[3]=='t'&&q[4]=='r'&&q[5]=='='){src=l;break;}}
    }
    if(src){
      const char *q,*at=0;unsigned k=0;
      { static const char t15[]="15an "; for(unsigned t=0;t15[t]&&k<BP_COLS-1;++t)b[k++]=t15[t]; }
      for(q=src;*q;++q)if(*q=='@')at=q;
      for(q=src;*q && !(q[0]=='i'&&q[1]=='n'&&q[2]=='s'&&q[3]=='t'&&q[4]=='r'&&q[5]=='=');++q){}
      for(unsigned n=0;n<15&&q[n]&&q[n]!=' '&&k<BP_COLS-1;++n)b[k++]=q[n];
      if(at&&k<BP_COLS-2){b[k++]=' ';for(q=at;*q&&k<BP_COLS-1;++q)b[k++]=*q;}
      b[k]=0;line(23,b,0xffff8080);
    }
  }
}
